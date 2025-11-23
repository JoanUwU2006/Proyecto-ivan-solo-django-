# Biblioteca_proyecto/Biblioteca_app/models.py
from django.db import models
from django.contrib.auth.models import User
from datetime import date

# ✅ Modelo para las carreras
class Major(models.Model):
    
    # ✅ --- INICIO DE CAMBIO ---
    # Define la lista de abreviaturas que aparecerán en el dropdown.
    # Formato: (VALOR_EN_BD, ETIQUETA_HUMANA)
    ABBREVIATION_CHOICES = [
        ('LOG', 'LOG - Ingeniería en Logística'),
        ('TID', 'TID - Ing. en Tecnologías de la Información'),
        ('ARN', 'ARN - Ingeniería en Aeronáutica'),
        ('AGR', 'AGR - Ingeniería en Agrobiotecnología'),
        ('LOT', 'LOT - Ing. en Logística y Transporte'),
        ('SIC', 'SIC - Ing. en Sistemas Computacionales'),
        ('SIS', 'SIS - Lic. en Sistemas Estratégicos de Info.'),
        ('ADM', 'ADM - Licenciatura en Administración'),
        ('AGE', 'AGE - Lic. en Adm. y Gestión Empresarial'),
        ('AQB', 'AQB - Lic. en Arquitectura Bioclimática'),
        ('MEI', 'MEI - Lic. en Mercadotecnia Internacional'),
        ('NEM', 'NEM - Lic. en Negocios y Mercadotecnia'),
        # Puedes agregar más carreras y abreviaturas aquí
    ]
    # ✅ --- FIN DE CAMBIO ---

    name = models.CharField(max_length=100, unique=True)
    
    abbreviation = models.CharField(
        max_length=10, 
        unique=True, 
        null=True, 
        blank=True,
        choices=ABBREVIATION_CHOICES  # ✅ <-- ¡AQUÍ SE ASIGNA EL DROPDOWN!
    )
   
    def __str__(self):
        # Muestra la abreviatura si existe
        if self.abbreviation:
            return f"{self.name} ({self.abbreviation})"
        return self.name

# ✅ Nuevo modelo para los géneros
class Genre(models.Model):
    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.name

# Modelo para los libros
class Book(models.Model):
    title = models.CharField(max_length=200)
    author = models.CharField(max_length=200)
    isbn = models.CharField(max_length=13, unique=True)
    genre = models.ForeignKey(Genre, on_delete=models.SET_NULL, null=True, blank=True)
    major = models.ForeignKey(Major, on_delete=models.SET_NULL, null=True, blank=True)
    quantity = models.PositiveIntegerField(default=1)
    image = models.ImageField(upload_to='book_covers/', blank=True, null=True, default='book_covers/default.jpg')
    synopsis = models.TextField(blank=True, null=True)
    shelf = models.CharField(max_length=50, blank=True, null=True)

    def __str__(self):
        return f"{self.title} por {self.author}"

# ✅ Modelo para los préstamos
class Loan(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    loan_date = models.DateField(auto_now_add=True)
    due_date = models.DateField()
    is_returned = models.BooleanField(default=False)

    @property
    def fine(self):
        #calcula la multa 
        if self.is_returned:
            return 0
        today = date.today()
        if self.due_date < today:
            overdue_days = (today - self.due_date).days
            return overdue_days * 15
        return 0
    
    def __str__(self):
        return f"Préstamo de {self.book.title} a {self.user.username}"