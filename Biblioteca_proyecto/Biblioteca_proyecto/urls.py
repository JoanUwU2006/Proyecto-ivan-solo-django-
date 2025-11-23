# Biblioteca_proyecto/urls.py

from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.auth import views as auth_views
from Biblioteca_app import views

urlpatterns = [
    
    # --- PANEL DE ADMINISTRACIÓN (CBV) ---
    path('admin/', admin.site.urls),
    path('dashboard/', views.AdminDashboardView.as_view(), name='custom_dashboard'),
    
    # Rutas de Acción del Dashboard
    path('dashboard/add-book/', views.AdminAddBookView.as_view(), name='admin_add_book'),
    path('dashboard/create-loan/', views.AdminCreateLoanView.as_view(), name='admin_create_loan'),
    path('dashboard/return-loan/<int:loan_id>/', views.MarkLoanReturnedView.as_view(), name='mark_loan_returned'),
    path('dashboard/extend-loan/<int:loan_id>/', views.AdminExtendLoanView.as_view(), name='admin_extend_loan'),
    path('dashboard/report-pdf/', views.GenerateReportPDFView.as_view(), name='generate_report_pdf'),

    # --- RUTAS DEL SITIO WEB (CBV) ---
    path('', views.CatalogView.as_view(), name='catalog'),
    path('mis-prestamos/', views.MyLoansView.as_view(), name='my_loans'),
    
    # Flujo de Préstamo
    path('pedir-libro/<int:book_id>/', views.BookLoanView.as_view(), name='loan_book'),
    path('prestamo-exitoso/<int:loan_id>/', views.LoanSuccessView.as_view(), name='loan_success'),
    
    # Acción de devolución (Usuario o Admin)
    # Nota: Reutilizamos MarkLoanReturnedView ya que la lógica es la misma
    path('devolver-libro/<int:loan_id>/', views.MarkLoanReturnedView.as_view(), name='return_book'),

    # Utilidades
    path("select2/", include("django_select2.urls")),
    
    # --- AUTENTICACIÓN ---
    path('registro/', views.RegisterView.as_view(), name='register'),
    
    # Estas vistas de auth ya son CBVs nativas de Django, así que se quedan igual
    path('login/', auth_views.LoginView.as_view(template_name='registration/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='catalog'), name='logout'),

    # --- RECUPERACIÓN DE CONTRASEÑA (Auth Views Estándar) ---
    path('reset_password/', 
         auth_views.PasswordResetView.as_view(template_name='registration/password_reset_form.html'), 
         name='reset_password'),

    path('reset_password_sent/', 
         auth_views.PasswordResetDoneView.as_view(template_name='registration/password_reset_done.html'), 
         name='password_reset_done'),

    path('reset/<uidb64>/<token>/', 
         auth_views.PasswordResetConfirmView.as_view(template_name='registration/password_reset_confirm.html'), 
         name='password_reset_confirm'),

    path('reset_password_complete/', 
         auth_views.PasswordResetCompleteView.as_view(template_name='registration/password_reset_complete.html'), 
         name='password_reset_complete'),
]

# Configuración para servir archivos media en modo DEBUG
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)