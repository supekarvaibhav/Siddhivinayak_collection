from django.test import Client
c = Client()
r = c.post('/en/cart/add/', {'variant_id': 1, 'quantity': 1})
print('STATUS:', r.status_code)
if hasattr(r, 'url'):
    print('URL:', r.url)
