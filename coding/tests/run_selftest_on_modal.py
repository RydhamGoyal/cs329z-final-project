import modal
app = modal.App.lookup("cs329z-sandbox-smoke", create_if_missing=True)
img = modal.Image.debian_slim().apt_install("git").pip_install("pytest").add_local_dir("../svloop", "/opt/svloop", copy=True)
sb = modal.Sandbox.create(app=app, image=img, timeout=300)
p = sb.exec("bash","/opt/svloop/selftest.sh"); print(p.stdout.read()); print(p.stderr.read()[-1500:]); p.wait(); sb.terminate()
