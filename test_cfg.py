from uvie.application.config_loader import load_config
c = load_config('config.yaml')
print(c.security.allowed_input_roots)
