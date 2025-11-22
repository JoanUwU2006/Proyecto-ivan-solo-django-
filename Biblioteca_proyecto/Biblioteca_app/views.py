from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth import login
from django.contrib import messages
from django.db.models import Q, Count, Sum
from django import forms
from django.contrib.auth.models import User
from .models import Book, Loan, Major, Genre
from .forms import LoanForm, UserRegisterForm, BookForm, AdminLoanForm # Necesitarás crear forms.py / Importa los nuevos forms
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
from django.conf import settings #

# 1. VISTA DEL CATÁLOGO (Reemplaza a BookViewSet)
def catalog_view(request):
    query = request.GET.get('q', '')
    major_id = request.GET.get('major', '') # Nuevo filtro
    
    books = Book.objects.all()
    majors = Major.objects.all() # Necesitamos pasar las carreras al template
    
    # Filtro de búsqueda textual
    if query:
        books = books.filter(
            Q(title__icontains=query) | 
            Q(author__icontains=query) |
            Q(isbn__icontains=query)
        )
    
    # Filtro por carrera (Dropdown)
    if major_id:
        books = books.filter(major_id=major_id)
    
    return render(request, 'catalog.html', {
        'books': books, 
        'query': query, 
        'majors': majors, # Pasamos las carreras
        'selected_major': int(major_id) if major_id else '' 
    })

# 2. VISTA DETALLE/PRÉSTAMO (Reemplaza a BookingModal.js)
@login_required
def book_loan_view(request, book_id):
    book = get_object_or_404(Book, id=book_id)
    
    if request.method == 'POST':
        form = LoanForm(request.POST)
        if form.is_valid():
            if book.quantity > 0:
                # 1. Guardar el préstamo y actualizar stock
                loan = form.save(commit=False)
                loan.user = request.user
                loan.book = book
                loan.save()
                
                book.quantity -= 1
                book.save()
                
                # ============================================================
                # ✅ INICIO: LÓGICA DE ENVÍO DE CORREO CON QR
                # ============================================================
                try:
                    # A. Generar la imagen QR en memoria
                    qr_content = f"ID:{loan.id}|Libro:{loan.book.title}|User:{request.user.username}"
                    qr_img = qrcode.make(qr_content)
                    buffer = BytesIO()
                    qr_img.save(buffer, format="PNG")
                    qr_image_data = buffer.getvalue()

                    # B. Renderizar el contenido HTML del correo
                    html_content = render_to_string('emails/loan_email.html', {
                        'loan': loan,
                        'user': request.user,
                    })
                    text_content = strip_tags(html_content) # Versión texto plano por si falla HTML

                    # C. Configurar el mensaje
                    subject = f"Ticket de Préstamo: {book.title}"
                    from_email = settings.EMAIL_HOST_USER
                    to_email = [request.user.email]

                    # Creamos el objeto EmailMultiAlternatives
                    msg = EmailMultiAlternatives(subject, text_content, from_email, to_email)
                    msg.attach_alternative(html_content, "text/html")

                    # D. Adjuntar la imagen QR como contenido en línea (CID)
                    # Esto es clave para que <img src="cid:qrcode"> funcione
                    image = MIMEImage(qr_image_data)
                    image.add_header('Content-ID', '<qrcode>') 
                    image.add_header('Content-Disposition', 'inline', filename='qrcode.png')
                    msg.attach(image)

                    # E. Enviar
                    msg.send(fail_silently=False)
                    print("Correo enviado exitosamente.") # Para depuración en consola

                except Exception as e:
                    # Si falla el correo, NO detenemos el proceso, solo lo registramos
                    print(f"ERROR enviando correo: {e}")
                    messages.warning(request, "El préstamo se registró, pero hubo un error al enviar el ticket por correo.")
                # ============================================================
                # FIN LÓGICA DE EMAIL
                # ============================================================

                # Redirigir a la vista del ticket en pantalla (la que hicimos antes)
                return redirect('loan_success', loan_id=loan.id)
            else:
                messages.error(request, 'No hay copias disponibles.')
    else:
        form = LoanForm()

    return render(request, 'loan_confirm.html', {'book': book, 'form': form})

# 3. VISTA MIS PRÉSTAMOS (Reemplaza a LoanPanel.js)
@login_required
def my_loans_view(request):
    loans = Loan.objects.filter(user=request.user).order_by('-loan_date')
    return render(request, 'my_loans.html', {'loans': loans})

# 4. REGISTRO (Reemplaza a RegisterViewSet)
def register_view(request):
    if request.method == 'POST':
        form = UserRegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user) # Login automático
            return redirect('catalog')
    else:
        form = UserRegisterForm()
    return render(request, 'registration/register.html', {'form': form})





@staff_member_required
def custom_admin_dashboard(request):
    # 1. Estadísticas Generales
    total_books = Book.objects.aggregate(total= Sum('quantity'))['total'] or 0
    active_loans_count = Loan.objects.filter(is_returned=False).count()
    
    # Préstamos vencidos (due_date < hoy y no devueltos)
    today = timezone.localdate()
    delayed_loans_count = Loan.objects.filter(due_date__lt=today, is_returned=False).count()
    
    # 2. Lógica de Pestañas (Tablas)
    active_tab = request.GET.get('tab', 'active') # Por defecto 'active'
    
    loans_list = []
    if active_tab == 'active':
        loans_list = Loan.objects.filter(is_returned=False).order_by('due_date')
    elif active_tab == 'delayed':
        loans_list = Loan.objects.filter(due_date__lt=today, is_returned=False).order_by('due_date')
    elif active_tab == 'history':
        loans_list = Loan.objects.all().order_by('-loan_date')[:50] # Últimos 50

    # 3. Datos para las Gráficas (Chart.js)
    # Ejemplo: Préstamos por Carrera
    loans_by_major = Loan.objects.values('book__major__name').annotate(count=Count('id'))
    
    # Preparamos datos para enviar a JavaScript (JSON)
    chart_labels = [item['book__major__name'] for item in loans_by_major if item['book__major__name']]
    chart_data = [item['count'] for item in loans_by_major if item['book__major__name']]

    context = {
        'total_books': total_books,
        'active_loans_count': active_loans_count,
        'delayed_loans_count': delayed_loans_count,
        'loans_list': loans_list,
        'active_tab': active_tab,
        'today': today,
        # Datos para JS convertidos a string seguro
        'chart_labels_json': json.dumps(chart_labels),
        'chart_data_json': json.dumps(chart_data),
    }
    
    return render(request, 'Biblioteca_app/admin_dashboard.html', context)



class BookForm(forms.ModelForm):
    class Meta:
        model = Book
        fields = '__all__' # O lista los campos específicos
        widgets = {
            'title': forms.TextInput(attrs={'class': 'border p-2 rounded w-full'}),
            # ... puedes personalizar el estilo aquí
        }

class AdminLoanForm(forms.ModelForm):
    # Campos extra para seleccionar usuario y libro
    user = forms.ModelChoiceField(queryset=User.objects.all(), label="Usuario")
    book = forms.ModelChoiceField(queryset=Book.objects.filter(quantity__gt=0), label="Libro Disponible")
    
    class Meta:
        model = Loan
        fields = ['user', 'book', 'due_date']
        widgets = {
            'due_date': forms.DateInput(attrs={'type': 'date', 'class': 'border p-2 rounded'}),
        }

class ExtendLoanForm(forms.Form):
    new_due_date = forms.DateField(
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'border p-2 rounded'}),
        label="Nueva fecha de vencimiento"
    )

def is_staff(user):
    return user.is_authenticated and user.is_staff

@user_passes_test(is_staff)
def custom_admin_dashboard(request):
    # --- 1. Estadísticas Generales ---
    total_books = Book.objects.aggregate(total=Sum('quantity'))['total'] or 0
    active_loans_count = Loan.objects.filter(is_returned=False).count()
    today = timezone.localdate()
    delayed_loans_count = Loan.objects.filter(due_date__lt=today, is_returned=False).count()
    
    # --- 2. Lógica de Pestañas y Tablas ---
    active_tab = request.GET.get('tab', 'active')
    
    loans_list = []
    if active_tab == 'active':
        loans_list = Loan.objects.filter(is_returned=False).select_related('user', 'book').order_by('due_date')
    elif active_tab == 'delayed':
        loans_list = Loan.objects.filter(due_date__lt=today, is_returned=False).select_related('user', 'book').order_by('due_date')
    elif active_tab == 'history':
        loans_list = Loan.objects.all().select_related('user', 'book').order_by('-loan_date')[:50]

    # --- 3. Gráficas (Chart.js) ---
    loans_by_major = Loan.objects.values('book__major__name').annotate(count=Count('id'))
    chart_labels = [item['book__major__name'] for item in loans_by_major if item['book__major__name']]
    chart_data = [item['count'] for item in loans_by_major if item['book__major__name']]

    # --- 4. Inicializar Formularios ---
    book_form = BookForm()
    loan_form = AdminLoanForm()

    context = {
        'total_books': total_books,
        'active_loans_count': active_loans_count,
        'delayed_loans_count': delayed_loans_count,
        'loans_list': loans_list,
        'active_tab': active_tab,
        'today': today,
        'chart_labels_json': json.dumps(chart_labels),
        'chart_data_json': json.dumps(chart_data),
        'book_form': book_form,     # Formulario para el template
        'loan_form': loan_form,     # Formulario para el template
    }
    
    return render(request, 'admin_dashboard.html', context)


# --- NUEVAS VISTAS PARA ACCIONES DEL DASHBOARD ---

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
                # Reducir inventario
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
        
        # Devolver inventario
        book = loan.book
        book.quantity += 1
        book.save()
        
        messages.success(request, f"Libro '{book.title}' marcado como devuelto.")
    
    return redirect(request.META.get('HTTP_REFERER', 'custom_dashboard'))

@user_passes_test(lambda u: u.is_staff)
def admin_extend_loan(request, loan_id):
    loan = get_object_or_404(Loan, id=loan_id)
    
    # Calculamos la fecha sugerida (hoy + 7 días) para el valor inicial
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
        # Pre-llenamos el formulario con la fecha máxima permitida
        form = ExtendLoanForm(initial={'new_due_date': initial_date})

    return render(request, 'admin_loan_extend.html', {
        'form': form,
        'loan': loan
    })


@login_required
def loan_success_view(request, loan_id):
    loan = get_object_or_404(Loan, id=loan_id, user=request.user)
    
    # 1. Crear el contenido del QR (Igual que en tu React)
    qr_content = f"Libro: {loan.book.title}, ID Préstamo: {loan.id}"
    
    # 2. Generar la imagen QR
    qr_img = qrcode.make(qr_content)
    
    # 3. Convertir la imagen a base64 para mostrarla en HTML sin guardarla en disco
    buffer = BytesIO()
    qr_img.save(buffer, format="PNG")
    img_str = base64.b64encode(buffer.getvalue()).decode()
    
    return render(request, 'loan_ticket.html', {
        'loan': loan, 
        'qr_image': img_str
    })