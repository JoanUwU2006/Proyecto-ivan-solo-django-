# Biblioteca_proyecto/Biblioteca_app/serializers.py
from rest_framework import serializers
from django.contrib.auth.models import User
from .models import Book, Loan, Major, Genre 
import re 

class MajorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Major
        fields = ['id', 'name', 'abbreviation']

class GenreSerializer(serializers.ModelSerializer):
    class Meta:
        model = Genre
        fields = ['id', 'name']

class BookSerializer(serializers.ModelSerializer):
    genre = GenreSerializer(read_only=True)
    major = MajorSerializer(read_only=True)
    genre_id = serializers.PrimaryKeyRelatedField(
        queryset=Genre.objects.all(), source='genre', write_only=True, required=False, allow_null=True
    )
    major_id = serializers.PrimaryKeyRelatedField(
        queryset=Major.objects.all(), source='major', write_only=True, required=False, allow_null=True
    )
    class Meta:
        model = Book
        fields = '__all__'

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        # ✅ CAMBIO: Se añaden first_name, last_name y email para el frontend
        fields = ['id', 'username', 'is_staff', 'first_name', 'last_name', 'email']

class RegisterSerializer(serializers.ModelSerializer):
    """
    Serializador para el registro de usuarios.
    'username' es la matrícula (ej: 24TID001).
    'email' es el correo para notificaciones.
    """
    password = serializers.CharField(write_only=True)
    email = serializers.EmailField(required=True)

    class Meta:
        model = User
        fields = ('username', 'password', 'email', 'first_name')

    def validate_username(self, value):
        if not re.match(r'^\d{2}[A-Z]{2,4}\d{3}$', value):
            raise serializers.ValidationError(
                "Formato de matrícula inválido. Debe ser: 2 dígitos de año, "
                "2-4 letras de carrera (mayúsculas), 3 dígitos de ID. Ej: 24TID001"
            )
        try:
            career_abbrev = re.search(r'\d{2}([A-Z]{2,4})\d{3}', value).group(1)
            if not Major.objects.filter(abbreviation=career_abbrev).exists():
                raise serializers.ValidationError(f"La carrera '{career_abbrev}' no existe en la base de datos.")
        except (AttributeError, Major.DoesNotExist):
            raise serializers.ValidationError("No se pudo validar la carrera de la matrícula.")

        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError("Esta matrícula (username) ya está registrada.")
        
        return value

    def validate_email(self, value):
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("Este correo ya está registrado.")
        return value

    def create(self, validated_data):
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data['email'],
            password=validated_data['password'],
            first_name=validated_data.get('first_name', '')
        )
        return user


class LoanSerializer(serializers.ModelSerializer):
    """Serializador para el modelo de Préstamo."""
    user = UserSerializer(read_only=True)
    book = BookSerializer(read_only=True) 
    #Multa del JSON
    fine = serializers.ReadOnlyField()
    class Meta:
        model = Loan
        fields = '__all__'