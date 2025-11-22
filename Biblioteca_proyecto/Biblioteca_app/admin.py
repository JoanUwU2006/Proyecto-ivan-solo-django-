# Biblioteca_proyecto/Biblioteca_app/admin.py
from django.contrib import admin
from .models import Book, Loan, Major, Genre

# --- Administrador para Libros ---
class BookAdmin(admin.ModelAdmin):
    list_display = ('title', 'author', 'major', 'quantity')
    list_filter = ('major',)
    search_fields = ('title', 'author', 'isbn')

# ✅ --- INICIO DE CAMBIO ---
# 1. Creamos un Admin personalizado para Major
class MajorAdmin(admin.ModelAdmin):
    # Muestra el nombre y la abreviatura en la vista de lista
    list_display = ('name', 'abbreviation')
    # Permite buscar por ambos campos
    search_fields = ('name', 'abbreviation')
# ✅ --- FIN DE CAMBIO ---


# --- Registros del Sitio Admin ---
admin.site.register(Book, BookAdmin)
admin.site.register(Loan)
admin.site.register(Major, MajorAdmin) # <-- Se registra 'Major' con su clase 'MajorAdmin'
admin.site.register(Genre)