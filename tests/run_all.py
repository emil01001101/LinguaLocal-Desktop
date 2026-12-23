"""Run every check with a simulated Ollama server. No models or GPU are needed.

    python tests/run_all.py
"""
import subprocess,sys,os
from pathlib import Path
here=Path(__file__).resolve().parent
env=dict(os.environ,QT_QPA_PLATFORM='offscreen')
failed=[]
for name in ('check_models.py','check_pipeline.py','check_release.py','check_accuracy.py','check_performance.py','check_core.py','check_bench.py','check_eval.py'):
    print('==',name,flush=True)
    if subprocess.run([sys.executable,'-B',str(here/name)],env=env,timeout=600).returncode:failed.append(name)
print('FAILED: '+', '.join(failed) if failed else 'ALL CHECKS PASSED')
sys.exit(1 if failed else 0)
