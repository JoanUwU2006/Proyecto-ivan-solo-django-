# Biblioteca_app/management/commands/send_reminders.py

import sys
from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from Biblioteca_app.models import Loan # Importa tu modelo de Préstamo
from django.core.mail import EmailMultiAlternatives
from django.conf import settings
from email.header import Header
from email.utils import formataddr

class Command(BaseCommand):
    help = 'Envía correos de recordatorio para préstamos que vencen mañana.'

    def handle(self, *args, **options):
        
        # 1. Obtener la fecha de mañana
        # Usamos timezone.localdate() para asegurarnos de que coincida con la zona horaria del servidor
        tomorrow = timezone.localdate() + timedelta(days=1)
        
        # 2. Buscar los préstamos que vencen mañana y que no han sido devueltos
        loans_due_tomorrow = Loan.objects.filter(
            due_date=tomorrow,
            is_returned=False
        ).select_related('user', 'book') # Optimiza la consulta para incluir datos del usuario y libro

        if not loans_due_tomorrow.exists():
            self.stdout.write(self.style.SUCCESS(f'No hay préstamos que venzan mañana ({tomorrow}). No se enviaron correos.'))
            return

        self.stdout.write(f'Encontrados {loans_due_tomorrow.count()} préstamos que vencen mañana. Enviando correos...')
        
        sent_count = 0
        failed_count = 0

        # 3. Recorrer cada préstamo y enviar el correo
        for loan in loans_due_tomorrow:
            try:
                user = loan.user
                book = loan.book
                user_name = user.first_name if user.first_name else user.username

                # --- Lógica de Correo (Adaptada de tu views.py) ---
                
                # 1. Asunto (Subject) FORZADO a UTF-8
                subject_str = f'Recordatorio de Devolución - Biblioteca UPTREP'
                subject = Header(subject_str, 'utf-8')
                
                # 2. Forzar codificación del 'From' (Emisor)
                from_name = 'Biblioteca UPTREP'
                from_email_address = settings.EMAIL_HOST_USER
                from_email_formatted = formataddr((str(Header(from_name, 'utf-8')), from_email_address))
                
                recipient_list = [user.email]

                # 3. Definir el contenido de TEXTO
                text_content = f"""
                ¡Hola {user_name}!
                
                Este es un recordatorio amigable de que tu préstamo del libro "{book.title}" vence mañana, {loan.due_date.strftime('%d/%m/%Y')}.
                
                Por favor, asegúrate de devolverlo a tiempo para evitar retrasos.
                
                ID Préstamo: {str(loan.id)}
                Biblioteca UPTREP
                """

                # 4. Definir el contenido HTML
                html_content = f"""
                <html>
                    <head><meta http-equiv="Content-Type" content="text/html; charset=utf-8"></head>
                    <body style="font-family: Arial, sans-serif; margin: 20px; color: #333;">
                        <div style="max-width: 500px; margin: auto; border: 2px solid #2A7C3B; border-radius: 10px; overflow: hidden;">
                            <div style="background-color: #f4f4f4; padding: 20px; text-align: center; border-bottom: 1px solid #ddd;">
                                <h2 style="margin: 0; color: #2A7C3B;">Recordatorio de Devolución</h2>
                            </div>
                            <div style="padding: 30px;">
                                <p>¡Hola <strong>{user_name}</strong>!</p>
                                <p>Este es un recordatorio amigable de que tu préstamo del libro:</p>
                                <h3 style="text-align: center; color: #1f2937;">{book.title}</h3>
                                <p>Vence <strong>mañana, {loan.due_date.strftime('%d de %B, %Y')}</strong>.</p>
                                <p>Por favor, asegúrate de devolverlo a tiempo para evitar retrasos.</p>
                                <p style="font-size: 12px; color: #888; margin-top: 20px;">ID Préstamo: {str(loan.id)}</p>
                            </div>
                            <div style="background-color: #f4f4f4; padding: 15px; text-align: center; font-size: 12px; color: #777;">
                                Biblioteca UPTREP
                            </div>
                        </div>
                    </body>
                </html>
                """

                # 5. Crear y enviar el correo
                msg = EmailMultiAlternatives(
                    subject=str(subject),
                    body=text_content,
                    from_email=from_email_formatted,
                    to=recipient_list,
                    alternatives=[(html_content, 'text/html')]
                )
                msg.encoding = 'utf-8' # Forzar codificación maestra
                msg.send(fail_silently=False)
                
                sent_count += 1

            except Exception as e:
                failed_count += 1
                # Escribir el error en la consola
                self.stderr.write(self.style.ERROR(f'Error enviando correo a {user.email} (Préstamo {loan.id}): {repr(e)}'))
                # Imprimir en stderr para que se capture en logs
                sys.stderr.write(f'Error en send_reminders (Préstamo {loan.id}): {repr(e)}\n')

        # 4. Reporte final en la consola
        self.stdout.write(self.style.SUCCESS(f'Proceso completado. Enviados: {sent_count}. Fallidos: {failed_count}.'))