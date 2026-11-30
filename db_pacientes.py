"""Registro de pacientes y evaluaciones en MySQL (InMotion).

Si faltan las variables DB_HOST / DB_NAME / DB_USER / DB_PASS (por ejemplo en Railway)
todas las funciones no hacen nada. Ningún error de la base corta el flujo del formulario:
los correos y el plan siguen saliendo aunque la base falle.

Asociación del paciente:
  1. Por documento (tipo + país + número normalizado).
  2. Si el documento es nuevo pero coincide celular o correo con un paciente existente,
     se crea un paciente nuevo marcado con `posible_duplicado_de` para que la clínica confirme.
  3. Sin documento (cuestionarios .docx viejos): se busca por celular o correo; si no hay,
     paciente nuevo.
"""
import os, re, json, threading
from datetime import datetime

TIPOS_DOC = ('cedula', 'carne_residente', 'pasaporte')

_tablas_listas = False
_lock = threading.Lock()

ESQUEMA = [
    """CREATE TABLE IF NOT EXISTS pacientes (
        id INT AUTO_INCREMENT PRIMARY KEY,
        nombre VARCHAR(200) NOT NULL,
        fecha_nacimiento DATE NULL,
        sexo VARCHAR(20) NULL,
        celular VARCHAR(40) NULL,
        celular_norm VARCHAR(20) NULL,
        email VARCHAR(200) NULL,
        email_norm VARCHAR(200) NULL,
        posible_duplicado_de INT NULL,
        creado DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        actualizado DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        INDEX idx_cel (celular_norm),
        INDEX idx_email (email_norm)
    ) DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
    """CREATE TABLE IF NOT EXISTS documentos (
        id INT AUTO_INCREMENT PRIMARY KEY,
        paciente_id INT NOT NULL,
        tipo VARCHAR(20) NOT NULL,
        pais VARCHAR(60) NOT NULL DEFAULT 'PANAMA',
        numero VARCHAR(60) NOT NULL,
        numero_norm VARCHAR(60) NOT NULL,
        creado DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE KEY uq_doc (tipo, pais, numero_norm),
        INDEX idx_pac (paciente_id),
        FOREIGN KEY (paciente_id) REFERENCES pacientes(id)
    ) DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
    """CREATE TABLE IF NOT EXISTS evaluaciones (
        id INT AUTO_INCREMENT PRIMARY KEY,
        paciente_id INT NOT NULL,
        job_id VARCHAR(32) NOT NULL,
        session_id VARCHAR(80) NULL,
        origen VARCHAR(20) NOT NULL DEFAULT 'formulario',
        estado VARCHAR(20) NOT NULL DEFAULT 'recibido',
        peso VARCHAR(20) NULL,
        estatura VARCHAR(20) NULL,
        datos LONGTEXT NOT NULL,
        plan_url VARCHAR(500) NULL,
        borrador_url VARCHAR(500) NULL,
        error TEXT NULL,
        consentimiento_datos DATETIME NULL,
        creado DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        actualizado DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        UNIQUE KEY uq_job (job_id),
        INDEX idx_pac (paciente_id),
        FOREIGN KEY (paciente_id) REFERENCES pacientes(id)
    ) DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
]


def activa():
    return all(os.environ.get(k) for k in ('DB_HOST', 'DB_NAME', 'DB_USER', 'DB_PASS'))


def _conectar():
    import pymysql
    return pymysql.connect(
        host=os.environ['DB_HOST'], user=os.environ['DB_USER'],
        password=os.environ['DB_PASS'], database=os.environ['DB_NAME'],
        charset='utf8mb4', autocommit=False, connect_timeout=8,
        cursorclass=pymysql.cursors.DictCursor)


def _asegurar_tablas(con):
    global _tablas_listas
    if _tablas_listas:
        return
    with _lock:
        if _tablas_listas:
            return
        with con.cursor() as cur:
            for sql in ESQUEMA:
                cur.execute(sql)
        con.commit()
        _tablas_listas = True


# ── Normalización ────────────────────────────────────────────

def normalizar_tipo(tipo):
    t = (tipo or '').strip().lower()
    return t if t in TIPOS_DOC else ''


def normalizar_numero(tipo, numero):
    """Cédula: mayúsculas, separadores a guion, sin ceros a la izquierda en los grupos
    numéricos (8-0123-00456 == 8-123-456). Pasaporte y carné: solo letras y números."""
    n = (numero or '').upper().strip()
    if tipo == 'cedula':
        n = re.sub(r'[\s\.\-_/]+', '-', n)
        n = re.sub(r'[^A-Z0-9\-]', '', n).strip('-')
        partes = [p.lstrip('0') or '0' if p.isdigit() else p for p in n.split('-') if p]
        return '-'.join(partes)
    return re.sub(r'[^A-Z0-9]', '', n)


def normalizar_pais(tipo, pais):
    if tipo != 'pasaporte':
        return 'PANAMA'
    p = (pais or '').upper().strip()
    p = (p.replace('Á', 'A').replace('É', 'E').replace('Í', 'I')
          .replace('Ó', 'O').replace('Ú', 'U').replace('Ñ', 'N'))
    return re.sub(r'\s+', ' ', p) or 'SIN PAIS'


def _norm_cel(c):
    d = re.sub(r'\D', '', c or '')
    return d[-8:] if len(d) >= 8 else (d or None)  # últimos 8 dígitos: ignora +507 / +506


def _norm_email(e):
    e = (e or '').strip().lower()
    return e if '@' in e else None


def _fecha(f):
    try:
        return datetime.strptime((f or '').strip()[:10], '%Y-%m-%d').date()
    except Exception:
        return None


# ── Búsqueda / alta de paciente ──────────────────────────────

def _buscar_por_contacto(cur, cel, email):
    if cel:
        cur.execute('SELECT id FROM pacientes WHERE celular_norm=%s ORDER BY id LIMIT 1', (cel,))
        r = cur.fetchone()
        if r:
            return r['id']
    if email:
        cur.execute('SELECT id FROM pacientes WHERE email_norm=%s ORDER BY id LIMIT 1', (email,))
        r = cur.fetchone()
        if r:
            return r['id']
    return None


def _crear_paciente(cur, data, cel, email, duplicado_de=None):
    cur.execute(
        'INSERT INTO pacientes (nombre, fecha_nacimiento, sexo, celular, celular_norm, email, email_norm, posible_duplicado_de) '
        'VALUES (%s,%s,%s,%s,%s,%s,%s,%s)',
        ((data.get('nombre') or 'Sin nombre')[:200], _fecha(data.get('fechaNacimiento')),
         (data.get('sexo') or '')[:20] or None, (data.get('celular') or '')[:40] or None, cel,
         (data.get('email') or '')[:200] or None, email, duplicado_de))
    return cur.lastrowid


def _actualizar_contacto(cur, pid, data, cel, email):
    cur.execute(
        'UPDATE pacientes SET nombre=%s, '
        'fecha_nacimiento=COALESCE(%s, fecha_nacimiento), sexo=COALESCE(%s, sexo), '
        'celular=COALESCE(%s, celular), celular_norm=COALESCE(%s, celular_norm), '
        'email=COALESCE(%s, email), email_norm=COALESCE(%s, email_norm) WHERE id=%s',
        ((data.get('nombre') or 'Sin nombre')[:200], _fecha(data.get('fechaNacimiento')),
         (data.get('sexo') or '')[:20] or None, (data.get('celular') or '')[:40] or None, cel,
         (data.get('email') or '')[:200] or None, email, pid))


def _resolver_paciente(cur, data):
    tipo = normalizar_tipo(data.get('docTipo'))
    num_raw = (data.get('docNumero') or '').strip()
    cel, email = _norm_cel(data.get('celular')), _norm_email(data.get('email'))

    if tipo and num_raw:
        num = normalizar_numero(tipo, num_raw)
        pais = normalizar_pais(tipo, data.get('docPais'))
        cur.execute('SELECT paciente_id FROM documentos WHERE tipo=%s AND pais=%s AND numero_norm=%s',
                    (tipo, pais, num))
        r = cur.fetchone()
        if r:
            _actualizar_contacto(cur, r['paciente_id'], data, cel, email)
            return r['paciente_id']
        # Documento nuevo: si el contacto coincide con alguien, queda marcado para revisión
        posible = _buscar_por_contacto(cur, cel, email)
        pid = _crear_paciente(cur, data, cel, email, duplicado_de=posible)
        cur.execute('INSERT INTO documentos (paciente_id, tipo, pais, numero, numero_norm) VALUES (%s,%s,%s,%s,%s)',
                    (pid, tipo, pais, num_raw[:60], num))
        return pid

    # Sin documento
    pid = _buscar_por_contacto(cur, cel, email)
    if pid:
        _actualizar_contacto(cur, pid, data, cel, email)
        return pid
    return _crear_paciente(cur, data, cel, email)


# ── API pública ──────────────────────────────────────────────

def registrar_evaluacion(job_id, data, session_id=None, origen='formulario'):
    """Guarda (o actualiza si el job ya existe) la evaluación con todos los datos del formulario."""
    if not activa():
        return None
    con = None
    try:
        con = _conectar()
        _asegurar_tablas(con)
        with con.cursor() as cur:
            cur.execute('SELECT paciente_id FROM evaluaciones WHERE job_id=%s', (job_id,))
            if cur.fetchone():
                return None
            if session_id:
                # Regeneración desde el panel: misma sesión, se reutiliza la evaluación
                cur.execute('SELECT id, paciente_id FROM evaluaciones WHERE session_id=%s ORDER BY id DESC LIMIT 1',
                            (session_id,))
                r = cur.fetchone()
                if r:
                    cur.execute("UPDATE evaluaciones SET job_id=%s, estado='regenerando', error=NULL WHERE id=%s",
                                (job_id, r['id']))
                    con.commit()
                    return r['paciente_id']
            pid = _resolver_paciente(cur, data)
            consent = datetime.now() if data.get('consentimientoDatos') else None
            cur.execute(
                'INSERT INTO evaluaciones (paciente_id, job_id, session_id, origen, peso, estatura, datos, consentimiento_datos) '
                'VALUES (%s,%s,%s,%s,%s,%s,%s,%s)',
                (pid, job_id, session_id, origen, str(data.get('peso') or '')[:20] or None,
                 str(data.get('estatura') or '')[:20] or None,
                 json.dumps(data, ensure_ascii=False, default=str), consent))
        con.commit()
        print(f'[db] Evaluación {job_id} guardada (paciente {pid})')
        return pid
    except Exception as e:
        print(f'[db] Error registrando evaluación {job_id}: {e}')
        try:
            con and con.rollback()
        except Exception:
            pass
        return None
    finally:
        try:
            con and con.close()
        except Exception:
            pass


def actualizar_evaluacion(job_id, estado, plan_url=None, borrador_url=None, error=None):
    if not activa():
        return
    con = None
    try:
        con = _conectar()
        _asegurar_tablas(con)
        with con.cursor() as cur:
            cur.execute(
                'UPDATE evaluaciones SET estado=%s, plan_url=COALESCE(%s, plan_url), '
                'borrador_url=COALESCE(%s, borrador_url), error=%s WHERE job_id=%s',
                (estado, plan_url, borrador_url, (error or None) and str(error)[:5000], job_id))
        con.commit()
    except Exception as e:
        print(f'[db] Error actualizando evaluación {job_id}: {e}')
    finally:
        try:
            con and con.close()
        except Exception:
            pass
