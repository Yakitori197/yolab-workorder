from yolab_workorder.api import ready

if ready() != {"ready": True}:
    raise SystemExit("Unexpected readiness response")
print("Installed wheel ready")
