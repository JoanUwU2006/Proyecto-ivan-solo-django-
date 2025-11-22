from django import forms
from .models import Book, Loan, Major, Genre
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm
from django.utils import timezone
from datetime import timedelta

# --- 1. Formulario de Préstamo para USUARIOS (con restricción de fecha) ---
class LoanForm(forms.ModelForm):
    class Meta:
        model = Loan
        fields = ['due_date']
        widgets = {
            'due_date': forms.DateInput(attrs={
                'type': 'date', 
                'class': 'border p-2 rounded w-full focus:ring-2 focus:ring-[#2A7C3B] focus:outline-none'
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Calcular fechas
        today = timezone.localdate()
        min_date = today + timedelta(days=1)
        max_date = today + timedelta(days=7)
        
        # Inyectar atributos HTML min y max
        self.fields['due_date'].widget.attrs.update({
            'min': min_date.isoformat(),
            'max': max_date.isoformat()
        })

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

# --- 2. Formulario de Registro de Usuarios ---
class UserRegisterForm(UserCreationForm):
    email = forms.EmailField()
    first_name = forms.CharField(max_length=30)
    last_name = forms.CharField(max_length=30)

    class Meta:
        model = User
        fields = ['username', 'email', 'first_name', 'last_name']

# --- 3. Formulario de Libros ---
class BookForm(forms.ModelForm):
    class Meta:
        model = Book
        fields = ['title', 'author', 'isbn', 'genre', 'major', 'quantity', 'image', 'synopsis', 'shelf']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'w-full p-2 border rounded mb-2'}),
            'author': forms.TextInput(attrs={'class': 'w-full p-2 border rounded mb-2'}),
            'isbn': forms.TextInput(attrs={'class': 'w-full p-2 border rounded mb-2'}),
            'quantity': forms.NumberInput(attrs={'class': 'w-full p-2 border rounded mb-2'}),
            'shelf': forms.TextInput(attrs={'class': 'w-full p-2 border rounded mb-2', 'placeholder': 'Ej: Pasillo 3, Estante B'}),
            'synopsis': forms.Textarea(attrs={'class': 'w-full p-2 border rounded mb-2', 'rows': 3}),
            'genre': forms.Select(attrs={'class': 'w-full p-2 border rounded mb-2'}),
            'major': forms.Select(attrs={'class': 'w-full p-2 border rounded mb-2'}),
            'image': forms.FileInput(attrs={'class': 'w-full p-2 border rounded mb-2'}),
        }

# --- 4. Formulario de Préstamo para ADMIN (con restricción de fecha) ---
class AdminLoanForm(forms.ModelForm):
    user = forms.ModelChoiceField(
        queryset=User.objects.all(), 
        label="Usuario",
        widget=forms.Select(attrs={'class': 'w-full p-2 border rounded mb-2'})
    )
    book = forms.ModelChoiceField(
        queryset=Book.objects.filter(quantity__gt=0), 
        label="Libro Disponible",
        widget=forms.Select(attrs={'class': 'w-full p-2 border rounded mb-2'})
    )
    
    class Meta:
        model = Loan
        fields = ['user', 'book', 'due_date']
        widgets = {
            'due_date': forms.DateInput(attrs={
                'type': 'date', 
                'class': 'w-full p-2 border rounded mb-2 focus:ring-2 focus:ring-purple-600 focus:outline-none'
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Calcular fechas
        today = timezone.localdate()
        min_date = today + timedelta(days=1)
        max_date = today + timedelta(days=7)
        
        # Inyectar atributos HTML min y max
        self.fields['due_date'].widget.attrs.update({
            'min': min_date.isoformat(),
            'max': max_date.isoformat()
        })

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

# --- 5. Formulario para Extender Préstamo (Solo lógica de validación) ---
class ExtendLoanForm(forms.Form):
    new_due_date = forms.DateField(
        label="Nueva Fecha de Devolución",
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'w-full p-2 border rounded mb-2'})
    )

    def clean_new_due_date(self):
        date = self.cleaned_data['new_due_date']
        today = timezone.localdate()
        max_date = today + timedelta(days=7)

        if date < today:
            raise forms.ValidationError("La fecha no puede ser en el pasado.")
        
        if date > max_date:
            raise forms.ValidationError("No se puede extender el préstamo por más de 7 días a partir de hoy.")
            
        return date