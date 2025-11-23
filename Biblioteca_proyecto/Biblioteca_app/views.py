from django.contrib.auth.decorators import user_passes_test
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth import login
from django.contrib import messages
from django.db.models import Q, Count, Sum
from django import forms
from django.contrib.auth.models import User
from .models import Book, Loan, Major, Genre
# Importamos los formularios desde forms.py
from .forms import LoanForm, UserRegisterForm, BookForm, AdminLoanForm, ExtendLoanForm
from django.contrib.admin.views.decorators import staff_member_required
from django.utils import timezone
import json
from datetime import timedelta
import qrcode
from io import BytesIO
import base64
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from email.mime.image import MIMEImage
from django.conf import settings
from django.http import HttpResponse
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from django.db.models.functions import TruncMonth

# --- FUNCIÓN HELPER (MOVIDA AL INICIO PARA EVITAR ERROR) ---
def is_staff(user):
    return user.is_authenticated and user.is_staff

# --- VISTAS DEL SISTEMA ---

# 1. VISTA DEL CATÁLOGO
def catalog_view(request):
    query = request.GET.get('q', '')
    major_id = request.GET.get('major', '')
    
    books = Book.objects.all()
    majors = Major.objects.all()
    
    if query:
        books = books.filter(
            Q(title__icontains=query) | 
            Q(author__icontains=query) |
            Q(isbn__icontains=query)
        )
    
    if major_id:
        books = books.filter(major_id=major_id)
    
    return render(request, 'catalog.html', {
        'books': books, 
        'query': query, 
        'majors': majors,
        'selected_major': int(major_id) if major_id else '' 
    })

# 2. VISTA DETALLE/PRÉSTAMO
@login_required
def book_loan_view(request, book_id):
    book = get_object_or_404(Book, id=book_id)
    
    if request.method == 'POST':
        form = LoanForm(request.POST)
        if form.is_valid():
            if book.quantity > 0:
                loan = form.save(commit=False)
                loan.user = request.user
                loan.book = book
                loan.save()
                
                book.quantity -= 1
                book.save()
                
                # --- LÓGICA DE CORREO ---
                try:
                    qr_content = f"ID:{loan.id}|Libro:{loan.book.title}|User:{request.user.username}"
                    qr_img = qrcode.make(qr_content)
                    buffer = BytesIO()
                    qr_img.save(buffer, format="PNG")
                    qr_image_data = buffer.getvalue()

                    html_content = render_to_string('emails/loan_email.html', {
                        'loan': loan,
                        'user': request.user,
                    })
                    text_content = strip_tags(html_content)

                    subject = f"Ticket de Préstamo: {book.title}"
                    from_email = settings.EMAIL_HOST_USER
                    to_email = [request.user.email]

                    msg = EmailMultiAlternatives(subject, text_content, from_email, to_email)
                    msg.attach_alternative(html_content, "text/html")

                    image = MIMEImage(qr_image_data)
                    image.add_header('Content-ID', '<qrcode>') 
                    image.add_header('Content-Disposition', 'inline', filename='qrcode.png')
                    msg.attach(image)

                    msg.send(fail_silently=False)
                    print("Correo enviado exitosamente.")

                except Exception as e:
                    print(f"ERROR enviando correo: {e}")
                    messages.warning(request, "El préstamo se registró, pero hubo un error al enviar el ticket por correo.")
                
                return redirect('loan_success', loan_id=loan.id)
            else:
                messages.error(request, 'No hay copias disponibles.')
    else:
        form = LoanForm()

    return render(request, 'loan_confirm.html', {'book': book, 'form': form})

# 3. VISTA MIS PRÉSTAMOS
@login_required
def my_loans_view(request):
    user = request.user
    
    active_loans = Loan.objects.filter(
        user=user, 
        is_returned=False
    ).select_related('book').order_by('-loan_date')

    returned_loans_history = Loan.objects.filter(
        user=user, 
        is_returned=True
    ).select_related('book').order_by('-loan_date')

    context = {
        'active_loans': active_loans,
        'returned_loans_history': returned_loans_history,
    }
    return render(request, 'my_loans.html', context)

# 4. REGISTRO
def register_view(request):
    if request.method == 'POST':
        form = UserRegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('catalog')
    else:
        form = UserRegisterForm()
    return render(request, 'registration/register.html', {'form': form})

# 5. DASHBOARD DE ADMINISTRADOR (VERSIÓN COMPLETA)
@user_passes_test(is_staff)
def custom_admin_dashboard(request):
    # Estadísticas Generales
    total_books = Book.objects.aggregate(total=Sum('quantity'))['total'] or 0
    active_loans_count = Loan.objects.filter(is_returned=False).count()
    today = timezone.localdate()
    delayed_loans_count = Loan.objects.filter(due_date__lt=today, is_returned=False).count()
    total_loans_history = Loan.objects.count()

    # Lógica de Pestañas
    active_tab = request.GET.get('tab', 'active')
    
    loans_list = []
    if active_tab == 'active':
        loans_list = Loan.objects.filter(is_returned=False).select_related('user', 'book').order_by('due_date')
    elif active_tab == 'delayed':
        loans_list = Loan.objects.filter(due_date__lt=today, is_returned=False).select_related('user', 'book').order_by('due_date')
    elif active_tab == 'history':
        loans_list = Loan.objects.all().select_related('user', 'book').order_by('-loan_date')[:50]

    # Datos para Gráficas
    # A. Préstamos por Carrera
    loans_by_major = Loan.objects.values('book__major__name').annotate(count=Count('id'))
    major_labels = [item['book__major__name'] for item in loans_by_major if item['book__major__name']]
    major_data = [item['count'] for item in loans_by_major if item['book__major__name']]

    # B. Préstamos por Género
    loans_by_genre = Loan.objects.values('book__genre__name').annotate(count=Count('id'))
    genre_labels = [item['book__genre__name'] for item in loans_by_genre if item['book__genre__name']]
    genre_data = [item['count'] for item in loans_by_genre if item['book__genre__name']]

    # C. Préstamos por Mes
    loans_by_month = Loan.objects.annotate(month=TruncMonth('loan_date')).values('month').annotate(count=Count('id')).order_by('month')
    month_labels = [item['month'].strftime('%B %Y') for item in loans_by_month]
    month_data = [item['count'] for item in loans_by_month]

    book_form = BookForm()
    loan_form = AdminLoanForm()

    context = {
        'total_books': total_books,
        'active_loans_count': active_loans_count,
        'delayed_loans_count': delayed_loans_count,
        'total_loans_history': total_loans_history,
        'loans_list': loans_list,
        'active_tab': active_tab,
        'today': today,
        'book_form': book_form,
        'loan_form': loan_form,
        'major_labels': json.dumps(major_labels),
        'major_data': json.dumps(major_data),
        'genre_labels': json.dumps(genre_labels),
        'genre_data': json.dumps(genre_data),
        'month_labels': json.dumps(month_labels),
        'month_data': json.dumps(month_data),
    }
    
    return render(request, 'admin_dashboard.html', context)

# --- ACCIONES DEL DASHBOARD ---

@user_passes_test(is_staff)
def admin_add_book(request):
    if request.method == 'POST':
        form = BookForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            messages.success(request, "Libro añadido correctamente.")
        else:
            messages.error(request, "Error al añadir el libro. Revisa los campos.")
    return redirect('custom_dashboard')

@user_passes_test(is_staff)
def admin_create_loan(request):
    if request.method == 'POST':
        form = AdminLoanForm(request.POST)
        if form.is_valid():
            loan = form.save(commit=False)
            book = loan.book
            
            if book.quantity > 0:
                loan.save()
                book.quantity -= 1
                book.save()
                messages.success(request, f"Préstamo creado para {loan.user.username}.")
            else:
                messages.error(request, "El libro seleccionado no tiene copias disponibles.")
        else:
            messages.error(request, "Error en el formulario de préstamo.")
    return redirect('custom_dashboard')

@user_passes_test(is_staff)
def mark_loan_returned(request, loan_id):
    loan = get_object_or_404(Loan, id=loan_id)
    if not loan.is_returned:
        loan.is_returned = True
        loan.save()
        
        book = loan.book
        book.quantity += 1
        book.save()
        
        messages.success(request, f"Libro '{book.title}' marcado como devuelto.")
    
    return redirect(request.META.get('HTTP_REFERER', 'custom_dashboard'))

@user_passes_test(is_staff)
def admin_extend_loan(request, loan_id):
    loan = get_object_or_404(Loan, id=loan_id)
    initial_date = timezone.localdate() + timedelta(days=7)

    if request.method == 'POST':
        form = ExtendLoanForm(request.POST)
        if form.is_valid():
            new_date = form.cleaned_data['new_due_date']
            loan.due_date = new_date
            loan.save()
            messages.success(request, f"Préstamo extendido exitosamente hasta el {new_date.strftime('%d/%m/%Y')}.")
            return redirect('custom_dashboard')
    else:
        form = ExtendLoanForm(initial={'new_due_date': initial_date})

    return render(request, 'admin_loan_extend.html', {
        'form': form,
        'loan': loan
    })

@login_required
def loan_success_view(request, loan_id):
    loan = get_object_or_404(Loan, id=loan_id, user=request.user)
    qr_content = f"Libro: {loan.book.title}, ID Préstamo: {loan.id}"
    qr_img = qrcode.make(qr_content)
    buffer = BytesIO()
    qr_img.save(buffer, format="PNG")
    img_str = base64.b64encode(buffer.getvalue()).decode()
    
    return render(request, 'loan_ticket.html', {
        'loan': loan, 
        'qr_image': img_str
    })

@user_passes_test(is_staff) 
def return_book(request, loan_id):
    # Nota: Quitamos 'user=request.user' del get_object_or_404 para que el admin
    # pueda devolver el libro de CUALQUIER usuario, no solo los suyos.
    loan = get_object_or_404(Loan, id=loan_id)
    
    if request.method == 'POST':
        if not loan.is_returned:
            loan.is_returned = True
            loan.save()
            
            book = loan.book
            book.quantity += 1
            book.save()
            
            messages.success(request, f"El libro '{book.title}' ha sido devuelto exitosamente.")
        
    # Redirigir a donde tenga sentido. Como es admin, quizás al dashboard
    # o a la página anterior.
    return redirect(request.META.get('HTTP_REFERER', 'custom_dashboard'))

@staff_member_required
def generate_report_pdf(request):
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