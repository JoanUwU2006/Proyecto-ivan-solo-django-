# from django.contrib import admin  <-- Ya no es estrictamente necesario si quitas la ruta, pero no estorba.
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from Biblioteca_app import views 
from django.contrib.auth import views as auth_views
from django.contrib import admin 

urlpatterns = [
    
    

    # --- TU PANEL PERSONALIZADO ---
    # Puedes dejarlo en 'dashboard/' o incluso cambiarlo a 'admin/' si prefieres esa URL
    path('dashboard/', views.custom_admin_dashboard, name='custom_dashboard'),
    path('admin/', admin.site.urls), 
    
 # Rutas de Acción del Dashboard (Necesarias para que funcione tu HTML)
    path('dashboard/add-book/', views.admin_add_book, name='admin_add_book'),
    path('dashboard/create-loan/', views.admin_create_loan, name='admin_create_loan'),
    path('dashboard/return-loan/<int:loan_id>/', views.mark_loan_returned, name='mark_loan_returned'),
    path('dashboard/extend-loan/<int:loan_id>/', views.admin_extend_loan, name='admin_extend_loan'),
    

    # --- RUTAS DEL SITIO WEB (HTML) ---
    path('', views.catalog_view, name='catalog'),
    path('mis-prestamos/', views.my_loans_view, name='my_loans'),
    path('pedir-libro/<int:book_id>/', views.book_loan_view, name='loan_book'),
    path('prestamo-exitoso/<int:loan_id>/', views.loan_success_view, name='loan_success'),
    path('devolver-libro/<int:loan_id>/', views.return_book, name='return_book'),
    path('dashboard/report-pdf/', views.generate_report_pdf, name='generate_report_pdf'), # <--- NUEVA RUTA
    path("select2/", include("django_select2.urls")),
    
    # Autenticación
    path('registro/', views.register_view, name='register'),
    path('login/', auth_views.LoginView.as_view(template_name='registration/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='catalog'), name='logout'),


    # --- RUTAS DE RECUPERACIÓN DE CONTRASEÑA ---
    
    # 1. Formulario donde el usuario pone su email
    path('reset_password/', 
         auth_views.PasswordResetView.as_view(template_name='registration/password_reset_form.html'), 
         name='reset_password'),

    # 2. Mensaje de "Correo enviado con éxito"
    path('reset_password_sent/', 
         auth_views.PasswordResetDoneView.as_view(template_name='registration/password_reset_done.html'), 
         name='password_reset_done'),

    # 3. Link que llega al correo (Formulario para poner la nueva password)
    path('reset/<uidb64>/<token>/', 
         auth_views.PasswordResetConfirmView.as_view(template_name='registration/password_reset_confirm.html'), 
         name='password_reset_confirm'),

    # 4. Mensaje de "Contraseña cambiada exitosamente"
    path('reset_password_complete/', 
         auth_views.PasswordResetCompleteView.as_view(template_name='registration/password_reset_complete.html'), 
         name='password_reset_complete'),
         
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)