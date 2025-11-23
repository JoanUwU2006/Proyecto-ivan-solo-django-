from django import forms
from .models import Book, Loan, Major, Genre
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm
from django.utils import timezone
from datetime import timedelta
from django_select2 import forms as s2forms

# --- 1. Formulario de Préstamo para USUARIOS ---
class LoanForm(forms.ModelForm):
    class Meta:
        model = Loan
        fields = ['due_date']
        widgets = {
            'due_date': forms.DateInput(attrs={
                'type': 'date', 
                'class': 'form-control border-success shadow-sm'  # Clase Bootstrap
            }),
        }
    
    # ... (Mantén tus métodos __init__ y clean_due_date igual que antes) ...
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        today = timezone.localdate()
        min_date = today + timedelta(days=1)
        max_date = today + timedelta(days=7)
        self.fields['due_date'].widget.attrs.update({'min': min_date.isoformat(), 'max': max_date.isoformat()})

    def clean_due_date(self):
        date = self.cleaned_data['due_date']
        today = timezone.localdate()
        min_date = today + timedelta(days=1)
        max_date = today + timedelta(days=7)
        if date < min_date:
            raise forms.ValidationError("La fecha no puede ser anterior a mañana.")
        if date > max_date:
            raise forms.ValidationError("El préstamo no puede exceder los 7 días.")
        return date

# --- 2. Formulario de Registro (Sin cambios necesarios, usa lo default o personaliza si quieres) ---
class UserRegisterForm(UserCreationForm):
    # Definimos los campos adicionales con sus etiquetas en español
    email = forms.EmailField(label="Correo Electrónico", required=True)
    first_name = forms.CharField(label="Nombre(s)", max_length=30, required=True)
    last_name = forms.CharField(label="Apellidos", max_length=30, required=True)

    class Meta:
        model = User
        fields = ['username', 'email', 'first_name', 'last_name']
        # Aquí cambiamos la etiqueta visual de 'username' a 'Matrícula'
        labels = {
            'username': 'Matrícula',
        }
        # Opcional: Añadir un texto de ayuda
        help_texts = {
            'username': 'Ingresa tu matrícula de estudiante (Ej: 24TID001).',
        }

# --- 3. Formulario de Libros (ESTILIZADO) ---
class BookForm(forms.ModelForm):
    class Meta:
        model = Book
        fields = '__all__'
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control shadow-sm', 'placeholder': 'Ej: El Quijote'}),
            'author': forms.TextInput(attrs={'class': 'form-control shadow-sm', 'placeholder': 'Ej: Miguel de Cervantes'}),
            'isbn': forms.TextInput(attrs={'class': 'form-control shadow-sm', 'placeholder': '13 dígitos'}),
            'quantity': forms.NumberInput(attrs={'class': 'form-control shadow-sm'}),
            'shelf': forms.TextInput(attrs={'class': 'form-control shadow-sm', 'placeholder': 'Ej: Pasillo 3, Estante B'}),
            'synopsis': forms.Textarea(attrs={'class': 'form-control shadow-sm', 'rows': 4}),
            'genre': forms.Select(attrs={'class': 'form-select shadow-sm'}),
            'major': forms.Select(attrs={'class': 'form-select shadow-sm'}),
            'image': forms.FileInput(attrs={'class': 'form-control shadow-sm'}),
        }



class UserSearchWidget(s2forms.ModelSelect2Widget):
    search_fields = [
        "username__icontains",    # Buscar por matrícula
        "first_name__icontains",  # Buscar por nombre
        "last_name__icontains",   # Buscar por apellido
        "email__icontains",       # Buscar por correo
    ]
    # Esto define qué se muestra en cada opción del select (el JS lo renderiza)
    def label_from_instance(self, obj):
        return f"{obj.username} - {obj.first_name} {obj.last_name}"

# ✅ 2. Crear el Widget de Búsqueda de Libro (Opcional, pero recomendado)
class BookSearchWidget(s2forms.ModelSelect2Widget):
    search_fields = [
        "title__icontains",
        "isbn__icontains",
    ]            

# --- 4. Formulario de Préstamo ADMIN (ESTILIZADO) ---
class AdminLoanForm(forms.ModelForm):
    user = forms.ModelChoiceField(
        queryset=User.objects.all(),
        label="Usuario",
        widget= UserSearchWidget(attrs={
            'class': 'form-control', 
            'data-width': '100%', # Asegura que ocupe todo el ancho
            'data-placeholder': 'Escribe matrícula o nombre...' 
        }) 
    )
    
    book = forms.ModelChoiceField(
        queryset=Book.objects.filter(quantity__gt=0),
        label="Libro Disponible",
        widget=BookSearchWidget(attrs={
            'class': 'form-control', 
            'data-width': '100%',
            'data-placeholder': 'Busca por título o ISBN...'
        })
    )
    
    class Meta:
        model = Loan
        fields = ['user', 'book', 'due_date']
        widgets = {
            'due_date': forms.DateInput(attrs={
                'type': 'date', 
                'class': 'form-control shadow-sm text-center fw-bold text-success'
            }),
        }

    # ... (Mantén tus métodos __init__ y clean_due_date igual que antes) ...
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        today = timezone.localdate()
        min_date = today + timedelta(days=1)
        max_date = today + timedelta(days=7)
        self.fields['due_date'].widget.attrs.update({'min': min_date.isoformat(), 'max': max_date.isoformat()})

    def clean_due_date(self):
        date = self.cleaned_data['due_date']
        today = timezone.localdate()
        min_date = today + timedelta(days=1)
        max_date = today + timedelta(days=7)
        if date < min_date:
            raise forms.ValidationError("La fecha no puede ser anterior a mañana.")
        if date > max_date:
            raise forms.ValidationError("El préstamo no puede exceder los 7 días.")
        return date

# --- 5. Extender Préstamo ---
class ExtendLoanForm(forms.Form):
    new_due_date = forms.DateField(
        label="Nueva Fecha de Devolución",
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control shadow-sm'})
    )
    # (Mantén tu clean_new_due_date igual)
    def clean_new_due_date(self):
        date = self.cleaned_data['new_due_date']
        today = timezone.localdate()
        max_date = today + timedelta(days=7)
        if date < today:
            raise forms.ValidationError("La fecha no puede ser en el pasado.")
        if date > max_date:
            raise forms.ValidationError("No se puede extender el préstamo por más de 7 días a partir de hoy.")
        return date
    
