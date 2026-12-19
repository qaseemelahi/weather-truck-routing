wsgi_app = "config.wsgi:application"
bind = "0.0.0.0:8000"
workers = 2
# A plan waits on the router and the weather service, so each worker serves several at once.
# With threads, gunicorn's `timeout` is only a worker heartbeat, so it stays at its default:
# the plan's own deadline (docs/adr/0002) is what ends a slow request.
threads = 8
# Nothing here uses gunicornc, and its socket would need a home folder for the app user.
control_socket_disable = True
