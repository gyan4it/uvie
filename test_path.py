from uvie.application.config_loader import load_config
from uvie.security.path_validator import resolve_allowed_path
c = load_config('config.yaml')
p = resolve_allowed_path(r'C:\Users\Gyan4\Desktop\digital literacy hindi visual working handbook\renders\p001.png', c.security.allowed_input_roots)
print(p)
