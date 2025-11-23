# Biblioteca_proyecto/Biblioteca_app/views.py

# --- IMPORTACIONES ---
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login
from django.contrib import messages
from django.db.models import Q, Count, Sum
from django.db.models.functions import TruncMonth
from django.utils import timezone
from django.urls import reverse_lazy
from django.conf import settings
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from django.core.mail import EmailMultiAlternatives
from email.mime.image import MIMEImage

# Imports para Vistas Basadas en Clases (CBV)
from django.views.generic import CreateView, ListView, TemplateView, View, FormView
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin

# Imports de Librerías de Terceros
import json
from datetime import timedelta
import qrcode
from io import BytesIO
import base64
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

# Imports Locales
from django.contrib.auth.models import User
from .models import Book, Loan, Major, Genre
from .forms import LoanForm, UserRegisterForm, BookForm, AdminLoanForm, ExtendLoanForm


# --- MIXINS Y HELPERS ---

class StaffRequiredMixin(UserPassesTestMixin):
    """Mixin para restringir el acceso solo a usuarios Staff (Administradores)."""
    def test_func(self):
        return self.request.user.is_authenticated and self.request.user.is_staff


# --- VISTAS PÚBLICAS Y DE AUTENTICACIÓN ---

class RegisterView(CreateView):
    """Vista para el registro de nuevos usuarios."""
    template_name = 'registration/register.html'
    form_class = UserRegisterForm
    success_url = reverse_lazy('catalog')

    def form_valid(self, form):
        response = super().form_valid(form)
        # Loguear al usuario automáticamente tras el registro
        login(self.request, self.object)
        return response


class CatalogView(ListView):
    """Vista del catálogo de libros con búsqueda y filtros."""
    model = Book
    template_name = 'catalog.html'
    context_object_name = 'books'

    def get_queryset(self):
        queryset = super().get_queryset()
        
        query = self.request.GET.get('q', '')
        major_id = self.request.GET.get('major', '')
        
        if query:
            queryset = queryset.filter(
                Q(title__icontains=query) | 
                Q(author__icontains=query) |
                Q(isbn__icontains=query)
            )
        
        if major_id:
            queryset = queryset.filter(major_id=major_id)
        
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['majors'] = Major.objects.all()
        context['query'] = self.request.GET.get('q', '')
        
        major_id = self.request.GET.get('major', '')
        context['selected_major'] = int(major_id) if major_id else '' 
        return context


# --- VISTAS DE USUARIO (PRÉSTAMOS) ---

class BookLoanView(LoginRequiredMixin, CreateView):
    """Vista para solicitar un préstamo de libro."""
    model = Loan
    form_class = LoanForm
    template_name = 'loan_confirm.html'
    
    def get_book(self):
        return get_object_or_404(Book, id=self.kwargs['book_id'])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['book'] = self.get_book()
        return context

    def form_valid(self, form):
        book = self.get_book()
        
        if book.quantity <= 0:
            messages.error(self.request, 'No hay copias disponibles.')
            # Recargamos la vista con el error
            return self.render_to_response(self.get_context_data(form=form))

        # Guardar préstamo
        loan = form.save(commit=False)
        loan.user = self.request.user
        loan.book = book
        loan.save()
        
        # Actualizar stock
        book.quantity -= 1
        book.save()
        
        # Enviar correo
        self.send_confirmation_email(loan, book)
        
        return redirect('loan_success', loan_id=loan.id)

    def send_confirmation_email(self, loan, book):
        """Lógica encapsulada para envío de correo."""
        try:
            qr_content = f"ID:{loan.id}|Libro:{loan.book.title}|User:{self.request.user.username}"
            qr_img = qrcode.make(qr_content)
            buffer = BytesIO()
            qr_img.save(buffer, format="PNG")
            qr_image_data = buffer.getvalue()

            html_content = render_to_string('emails/loan_email.html', {
                'loan': loan,
                'user': self.request.user,
            })
            text_content = strip_tags(html_content)
            subject = f"Ticket de Préstamo: {book.title}"
            
            msg = EmailMultiAlternatives(
                subject, text_content, settings.EMAIL_HOST_USER, [self.request.user.email]
            )
            msg.attach_alternative(html_content, "text/html")

            image = MIMEImage(qr_image_data)
            image.add_header('Content-ID', '<qrcode>') 
            image.add_header('Content-Disposition', 'inline', filename='qrcode.png')
            msg.attach(image)

            msg.send(fail_silently=False)
            print("Correo enviado exitosamente.")

        except Exception as e:
            print(f"ERROR enviando correo: {e}")
            messages.warning(self.request, "El préstamo se registró, pero hubo un error al enviar el ticket por correo.")


class LoanSuccessView(LoginRequiredMixin, TemplateView):
    """Vista de éxito tras pedir un préstamo (Ticket)."""
    template_name = 'loan_ticket.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        loan = get_object_or_404(Loan, id=self.kwargs['loan_id'], user=self.request.user)
        
        # Generar QR para visualización en pantalla
        qr_content = f"Libro: {loan.book.title}, ID Préstamo: {loan.id}"
        qr_img = qrcode.make(qr_content)
        buffer = BytesIO()
        qr_img.save(buffer, format="PNG")
        img_str = base64.b64encode(buffer.getvalue()).decode()
        
        context['loan'] = loan
        context['qr_image'] = img_str
        return context


class MyLoansView(LoginRequiredMixin, ListView):
    """Vista para ver los préstamos del usuario."""
    model = Loan
    template_name = 'my_loans.html'
    context_object_name = 'active_loans'

    def get_queryset(self):
        # Préstamos activos
        return Loan.objects.filter(
            user=self.request.user, 
            is_returned=False
        ).select_related('book').order_by('-loan_date')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Historial de devueltos
        context['returned_loans_history'] = Loan.objects.filter(
            user=self.request.user, 
            is_returned=True
        ).select_related('book').order_by('-loan_date')
        return context


# --- PANEL DE ADMINISTRACIÓN (DASHBOARD) ---

class AdminDashboardView(StaffRequiredMixin, TemplateView):
    """Panel principal de administración."""
    template_name = 'admin_dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # 1. Estadísticas Generales
        today = timezone.localdate()
        context['total_books'] = Book.objects.aggregate(total=Sum('quantity'))['total'] or 0
        context['active_loans_count'] = Loan.objects.filter(is_returned=False).count()
        context['delayed_loans_count'] = Loan.objects.filter(due_date__lt=today, is_returned=False).count()
        context['total_loans_history'] = Loan.objects.count()
        context['today'] = today

        # 2. Lógica de Pestañas (Filtrado de la tabla)
        active_tab = self.request.GET.get('tab', 'active')
        search_query = self.request.GET.get('q_loan', '')  # <-- Capturamos la búsqueda

        context['active_tab'] = active_tab
        context['search_query'] = search_query
        
        # Queryset base dependiendo del TAB seleccionado
        loans_queryset = Loan.objects.none()

        if active_tab == 'active':
            loans_queryset = Loan.objects.filter(is_returned=False).select_related('user', 'book').order_by('due_date')
        elif active_tab == 'delayed':
            loans_queryset = Loan.objects.filter(due_date__lt=today, is_returned=False).select_related('user', 'book').order_by('due_date')
        elif active_tab == 'history':
            loans_queryset = Loan.objects.all().select_related('user', 'book').order_by('-loan_date')

        # 3. Aplicar Filtro de Búsqueda si existe
        if search_query and active_tab in ['active', 'delayed', 'history']:
            loans_queryset = loans_queryset.filter(
                Q(user__username__icontains=search_query) |
                Q(user__first_name__icontains=search_query) |
                Q(user__last_name__icontains=search_query) |
                Q(book__title__icontains=search_query) |
                Q(book__isbn__icontains=search_query)
            )
        
        # Limitar historial si no hay búsqueda (para no cargar todo)
        if active_tab == 'history' and not search_query:
            loans_queryset = loans_queryset[:50]

        context['loans_list'] = loans_queryset

        # 4. Formularios Vacíos (para los modales/pestañas de creación)
        context['book_form'] = BookForm()
        context['loan_form'] = AdminLoanForm()

        # 5. Datos para Gráficas (Chart.js)
        self._add_chart_data(context)
        
        return context

    def _add_chart_data(self, context):
        """Helper para procesar datos de gráficas."""
        # Por Carrera
        loans_by_major = Loan.objects.values('book__major__name').annotate(count=Count('id'))
        context['major_labels'] = json.dumps([item['book__major__name'] for item in loans_by_major if item['book__major__name']])
        context['major_data'] = json.dumps([item['count'] for item in loans_by_major if item['book__major__name']])

        # Por Género
        loans_by_genre = Loan.objects.values('book__genre__name').annotate(count=Count('id'))
        context['genre_labels'] = json.dumps([item['book__genre__name'] for item in loans_by_genre if item['book__genre__name']])
        context['genre_data'] = json.dumps([item['count'] for item in loans_by_genre if item['book__genre__name']])

        # Por Mes
        loans_by_month = Loan.objects.annotate(month=TruncMonth('loan_date')).values('month').annotate(count=Count('id')).order_by('month')
        context['month_labels'] = json.dumps([item['month'].strftime('%B %Y') for item in loans_by_month])
        context['month_data'] = json.dumps([item['count'] for item in loans_by_month])


# --- ACCIONES DEL ADMINISTRADOR ---

class AdminAddBookView(StaffRequiredMixin, CreateView):
    """Acción: Añadir Libro."""
    model = Book
    form_class = BookForm
    success_url = reverse_lazy('custom_dashboard')

    def form_valid(self, form):
        messages.success(self.request, "Libro añadido correctamente.")
        return super().form_valid(form)
    
    def form_invalid(self, form):
        messages.error(self.request, "Error al añadir el libro. Revisa los campos.")
        return redirect('custom_dashboard')


class AdminCreateLoanView(StaffRequiredMixin, CreateView):
    """Acción: Crear Préstamo manualmente."""
    model = Loan
    form_class = AdminLoanForm
    success_url = reverse_lazy('custom_dashboard')

    def form_valid(self, form):
        book = form.cleaned_data['book']
        if book.quantity > 0:
            loan = form.save(commit=False)
            loan.save()
            book.quantity -= 1
            book.save()
            messages.success(self.request, f"Préstamo creado para {loan.user.username}.")
            return redirect(self.success_url)
        else:
            messages.error(self.request, "El libro seleccionado no tiene copias disponibles.")
            return redirect('custom_dashboard')
    
    def form_invalid(self, form):
        messages.error(self.request, "Error en el formulario de préstamo.")
        return redirect('custom_dashboard')


class MarkLoanReturnedView(StaffRequiredMixin, View):
    """Acción: Marcar un préstamo como devuelto."""
    def get(self, request, loan_id):
        loan = get_object_or_404(Loan, id=loan_id)
        if not loan.is_returned:
            loan.is_returned = True
            loan.save()
            
            book = loan.book
            book.quantity += 1
            book.save()
            
            messages.success(request, f"Libro '{book.title}' marcado como devuelto.")
        
        return redirect(request.META.get('HTTP_REFERER', 'custom_dashboard'))

# Alias para 'return_book' si quieres mantener compatibilidad con URLs viejas
ReturnBookView = MarkLoanReturnedView


class AdminExtendLoanView(StaffRequiredMixin, FormView):
    """Acción: Extender fecha de préstamo."""
    form_class = ExtendLoanForm
    template_name = 'admin_loan_extend.html'
    success_url = reverse_lazy('custom_dashboard')

    def setup(self, request, *args, **kwargs):
        super().setup(request, *args, **kwargs)
        self.loan_obj = get_object_or_404(Loan, id=self.kwargs['loan_id'])

    def get_initial(self):
        # Por defecto, sugerimos 7 días más a partir de hoy
        return {'new_due_date': timezone.localdate() + timedelta(days=7)}

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['loan'] = self.loan_obj
        
        # Calculamos los límites para el calendario HTML
        today = timezone.localdate()
        context['min_date'] = (today + timedelta(days=1)).isoformat() # Mínimo mañana
        context['max_date'] = (today + timedelta(days=7)).isoformat() # Máximo en 7 días
        
        return context

    def form_valid(self, form):
        new_date = form.cleaned_data['new_due_date']
        self.loan_obj.due_date = new_date
        self.loan_obj.save()
        messages.success(self.request, f"Préstamo extendido exitosamente hasta el {new_date.strftime('%d/%m/%Y')}.")
        return super().form_valid(form)


class GenerateReportPDFView(StaffRequiredMixin, View):
    """Acción: Generar reporte PDF."""
    def get(self, request):
        # Lógica de generación del PDF (mantenida como helper function por claridad)
        return _generate_pdf_logic(request)


# --- HELPER FUNCTION: GENERACIÓN DE PDF ---
# Se mantiene fuera de la clase para no saturarla con lógica de ReportLab
def _generate_pdf_logic(request):
    response = HttpResponse(content_type='application/pdf')
    filename = f"reporte_biblioteca_{timezone.localdate().strftime('%d-%m-%Y')}.pdf"
    response['Content-Disposition'] = f'attachment; filename="{filename}"'

    doc = SimpleDocTemplate(response, pagesize=letter)
    elements = []
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        'TitleCustom',
        parent=styles['Title'],
        fontSize=24,
        spaceAfter=20,
        textColor=colors.HexColor('#2A7C3B')
    )

    elements.append(Paragraph("Reporte de Estado - Biblioteca UPTREP", title_style))
    elements.append(Paragraph(f"Generado el: {timezone.now().strftime('%d/%m/%Y %H:%M')}", styles['Normal']))
    elements.append(Paragraph(f"Generado por: {request.user.username}", styles['Normal']))
    elements.append(Spacer(1, 20))

    total_books = Book.objects.aggregate(total=Sum('quantity'))['total'] or 0
    active_loans = Loan.objects.filter(is_returned=False).count()
    delayed_loans = Loan.objects.filter(due_date__lt=timezone.localdate(), is_returned=False).count()

    summary_data = [
        ['Métrica', 'Valor'],
        ['Total Copias en Inventario', str(total_books)],
        ['Préstamos Activos', str(active_loans)],
        ['Préstamos Atrasados', str(delayed_loans)],
    ]

    t_summary = Table(summary_data, colWidths=[200, 100])
    t_summary.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (1, 0), colors.HexColor('#2A7C3B')),
        ('TEXTCOLOR', (0, 0), (1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]))
    
    elements.append(Paragraph("Resumen General", styles['Heading2']))
    elements.append(t_summary)
    elements.append(Spacer(1, 20))

    loans = Loan.objects.filter(is_returned=False).order_by('due_date')[:20]
    
    if loans:
        data = [['Libro', 'Usuario', 'Vence', 'Estado']]
        for loan in loans:
            status = "Atrasado" if loan.due_date < timezone.localdate() else "A tiempo"
            title = (loan.book.title[:30] + '..') if len(loan.book.title) > 30 else loan.book.title
            data.append([
                title,
                loan.user.username,
                loan.due_date.strftime('%d/%m/%Y'),
                status
            ])

        t = Table(data, colWidths=[220, 120, 80, 80])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ]))
        
        elements.append(Paragraph("Detalle de Préstamos Activos (Top 20 Próximos a Vencer)", styles['Heading2']))
        elements.append(t)

    doc.build(elements)
    return response