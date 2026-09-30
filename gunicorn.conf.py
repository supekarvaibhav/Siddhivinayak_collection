import os
workers = 2
timeout = 120
bind = "0.0.0.0:{}".format(os.environ.get("PORT", 8000))
accesslog = "-"
errorlog = "-"
