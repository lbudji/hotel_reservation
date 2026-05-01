import os
import django
import traceback

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'settings')
django.setup()

from django.test import RequestFactory
from django.contrib.auth.models import User
from django.contrib.sessions.middleware import SessionMiddleware
from django.contrib.messages.middleware import MessageMiddleware
from accounts.views import dashboard

rf = RequestFactory()
user = User.objects.filter(is_active=True).first()
if not user:
    user = User.objects.create_user('testuser', 'test@example.com', 'testpass')

req = rf.get('/accounts/dashboard/')
req.user = user
middleware = SessionMiddleware(lambda request: None)
middleware.process_request(req)
req.session.save()
msg_middleware = MessageMiddleware(lambda request: None)
msg_middleware.process_request(req)

try:
    response = dashboard(req)
    print('RESPONSE', type(response), getattr(response, 'status_code', None))
except Exception:
    traceback.print_exc()
