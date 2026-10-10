import os

# Railway injects PORT as an env var. os.environ.get with 'or' handles empty string too.
_port = os.environ.get("PORT") or "8000"

bind = "0.0.0.0:{}".format(_port)
workers = 2
timeout = 120
accesslog = "-"
errorlog = "-"



