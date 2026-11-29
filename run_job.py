"""Genera un plan en un proceso aparte (InMotion, WORKER_MODE=process).

La app lo lanza con setsid al recibir el formulario, así sigue corriendo aunque
Passenger apague la app por inactividad. Uso: python run_job.py <archivo .args>
"""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    args_path = sys.argv[1]
    with open(args_path, encoding='utf-8') as f:
        a = json.load(f)
    print(f"[run_job] pid {os.getpid()} job {a['job_id']}", flush=True)
    import app  # noqa: E402  (carga config, Cloudinary y catálogo)
    try:
        app.worker(a['job_id'], a['data'], a.get('faltantes') or [], a.get('fotos') or [],
                   a.get('modelo') or 'claude', a.get('session_id'))
    finally:
        try:
            os.unlink(args_path)
        except OSError:
            pass
    print(f"[run_job] fin job {a['job_id']}", flush=True)


if __name__ == '__main__':
    main()
