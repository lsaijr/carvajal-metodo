# Registro de Correcciones — Centro Carvajal

## 2026-10-27: La rutina diaria omitía la cena y no usaba el horario de la paciente

### Contexto

La clínica reportó que la rutina diaria del plan no incluye la cena.

### Causa raíz

1. `_datos_paciente()` no enviaba a la IA la hora en que la paciente se levanta ni la hora en que
   se acuesta (solo estaban en el Word), así que la IA inventaba el horario.
2. SYS1 limitaba la rutina a "Maximo 8 items" y no exigía las comidas; con despertar, piel,
   ejercicio, trabajo y dormir, la cena era lo primero que quedaba fuera.

### Corrección

- `_datos_paciente()` incluye "Hora en que se levanta / se acuesta".
- SYS1: rutina de 10 a 14 items en HH:MM, de la hora en que se levanta a la hora en que se acuesta
  (06:30 / 22:30 si no las indicó); desayuno, almuerzo y cena siempre como items propios, cena al
  menos 2 h antes de dormir; snacks según comidas al día (4+ → al menos uno); ajustada al horario
  laboral; `pilar` limitado a Nutricion/Actividad/Mental/Sueno/Estetico (los colores del plan).
- Red de seguridad en Python (`_completar_rutina`): ordena por hora (lo de madrugada al final) y
  agrega desayuno/almuerzo/cena si la IA los omitió.
- Probado con Claude real, solo la sección 1, sin correos: "PRUEBA Ana Rutina" (05:30–23:30,
  oficina, 4+ comidas) y "PRUEBA Luis Turno" (09:00–01:00, turno 14:00–23:00, 2 comidas). Ambas
  rutinas empiezan y terminan a sus horas, con las tres comidas, snacks y orden correcto.

## 2026-10-26: Menopausia mal registrada y campos que no llegaban al Word

### Contexto

La clínica reportó que temas como menopausia se llenan en el formulario pero no aparecen en el
Word del cuestionario.

### Causa raíz

1. `getYNValue()` buscaba la etiqueta por coincidencia parcial y se quedaba con la última fila
   que coincidía. "menopausia" también coincide con "Perimenopausia", así que el campo
   Menopausia (y `contraindications.Menopausia`, que usa la IA) guardaba la respuesta de
   Perimenopausia. Era el único choque de etiquetas del formulario.
2. `generar_docx_cuestionario()` no escribía varios campos que el formulario sí envía.

### Corrección

- `getYNValue()` busca primero la etiqueta exacta y solo después la parcial (en
  `formulario-produccion.html`, `formulario-demo.html` y `formulario.html`).
- El Word ahora incluye: dolor de cabeza, inflamación de articulaciones, dificultad para bajar de
  peso, lista de alergias con sus síntomas, alergia a tópicos, comidas al día, si va al baño a
  diario, qué incluye la rutina, láser actual; tratamientos previos y complicaciones toman
  también la respuesta Sí/No. Perimenopausia y andropausia salen como SÍ/NO (antes podía salir
  "No respondido").
- Probado: Word generado con datos de prueba y `getYNValue` en Chromium (Menopausia Sí /
  Perimenopausia No → Sí / No).

## 2026-10-07 al 2026-10-09: Seguridad clínica del plan (marcapasos, anticoagulantes), aviso al paciente y modo prueba de correo

### Contexto

El 7-oct se auditó campo por campo qué respuestas del formulario llegaban a la IA: de 107
respuestas alcanzables solo 74 llegaban; tras el commit `0af9367` llegan 97. Las 10 que siguen
fuera no hacen falta para el plan (celular, correo, cómo nos conoció, fecha/zona de "otro
tratamiento", "¿toma medicamentos?" como sí/no, "¿entiende que pueden necesitarse múltiples
sesiones?", "¿realiza rutina diaria?"; lo que incluye la rutina sí llega).
Con ese código, la paciente ficticia "PRUEBA Rosa Villalobos (ficticia)" (marcapasos, warfarina,
alergia a lidocaína, alergia a mariscos y maní, hinchazón y gases) generó un plan que excluía
HIFU/RF/electroporación (marcapasos), rellenos/hilos/plasma/Regenerador Facial (warfarina),
proponía rutina sin lidocaína y menú sin mariscos ni maní. **Pero seguía recomendando Toxina
Botulínica y Cellulite Shock (X-Wave), y afirmaba que la toxina era "segura para su perfil
clínico (sin contraindicación por marcapasos ni coagulación)".**

### Causa raíz

- El catálogo (`catalogo_tratamientos.json`) solo lista para la Toxina: embarazo, lactancia,
  infección activa y enfermedad neuromuscular. Rellenos, hilos, plasma, Capilar Plus,
  Regenerador Facial y RF con microagujas sí traen "Alteración coagulación". La IA excluyó
  lo que el catálogo decía y trató el catálogo como única fuente de verdad.
- El prompt de tratamientos (`SYS3`) empujaba a "Medicina Estética primera opción / al menos
  la mitad del plan" y la seguridad era una sola frase ("Verificar contraindicaciones").
- La warfarina llegaba como texto libre en "Medicamentos"; Python solo convertía en
  contraindicación activa el marcapasos y la alergia a tópicos.
- Nutrición y suplementos sí manejaron bien la warfarina (evitar exceso de vitamina K,
  omega 3, vitamina E): ahí la IA usó criterio médico general.

### Decisiones del usuario

- Las contraindicaciones son información para el **médico**; el plan del paciente solo debe
  llevar un aviso discreto (mismo tamaño de letra) que aclare que es una propuesta preliminar,
  no una recomendación abierta, y que requiere evaluación médica previa en la clínica.
- Idea aprobada a futuro: dos análisis de contraindicaciones, uno "según catálogo" y otro
  "según criterio médico general (IA)", solo para el correo interno del médico.
- Para medicamentos: instrucción a la IA de considerar medicamentos más allá del catálogo
  **y** una lista corta en Python como red de seguridad.

### Cambios (todo en `main`)

- `8b18905` — `app.py`, `plantilla_plan.html`, `plantilla_borrador.html`, `README.md`:
  - Pie del plan: se quitó "Revisado y validado por el equipo médico de Centro Carvajal"
    (decía lo contrario de la realidad) y se puso: *Propuesta preliminar elaborada con la
    información proporcionada; no constituye indicación médica ni recomendación abierta. Su
    validez y la realización de cualquier tratamiento requieren evaluación médica previa en
    Centro Carvajal. Centro Carvajal no se hace responsable por su uso fuera de la clínica ni
    por su aplicación por terceros.* (El texto de responsabilidad debe revisarlo quien lleve lo
    legal de la clínica.)
  - **`MAIL_TEST_ONLY`**: si esta variable de entorno existe, `enviar_resend()` manda todo solo
    a esa dirección, sin CC, con asunto `[MODO PRUEBA] ...`.
- `89c98a8` — `app.py`:
  - `_MEDICAMENTOS_RIESGO` + `_banderas_medicamentos()`: detectan en `medicamentos`/`condiciones`
    anticoagulantes/antiagregantes (warfarina, Xarelto, Eliquis, clopidogrel, aspirina...),
    isotretinoína, inmunosupresores/corticoides, oncológicos y fotosensibilizantes. Se suman a
    "CONTRAINDICACIONES ACTIVAS" en `_datos_paciente()`. Comprobado: warfarina, aspirina,
    Xarelto y Roaccutane se detectan; levotiroxina y "Ninguna" no. (Aspirina sola también
    marca: es conservador a propósito.)
  - `SYS3`: bloque **SEGURIDAD CLINICA** con prioridad máxima: aplicar conocimiento médico
    general más allá del catálogo; con anticoagulantes no recomendar procedimientos con aguja
    o que rompan la piel salvo valoración; con marcapasos/implantes no recomendar dispositivos de
    energía; ante duda, "requiere valoracion medica previa"; nunca escribir que un tratamiento
    es "seguro". La regla de Medicina Estética quedó subordinada a esa seguridad.
  - `SYS2`: considerar medicamentos y condiciones (alimentos, suplementos, ejercicio).

### Cómo se probó (de punta a punta, sin molestar a la clínica)

1. `railway variables --set MAIL_TEST_ONLY=isai.josue@gmail.com` y esperar el deploy.
2. Playwright (`node_modules` de `centrocarvajalweb`) abre `https://metodo.centrocarvajal.com/formulario`,
   inyecta una copia de `autofill-cuestionario.js` con la paciente ficticia (nombre
   "PRUEBA Rosa Villalobos (ficticia)", warfarina, alergia a lidocaína con descripción, marcapasos = Sí),
   avanza con `#btn-next` hasta "ENVIAR" y llama `submitForm()`. La validación exige describir
   cada alergia marcada "Sí".
3. Los dos correos (formulario recibido, plan IA generado) llegan solo a `isai.josue@gmail.com`;
   el plan HTML final queda en Cloudinary (enlace "Ver plan final" del correo).
4. **Al terminar:** `railway variable delete MAIL_TEST_ONLY` **y además** `railway redeploy --yes`
   (borrar la variable sola no redespliega y el contenedor sigue con ella). Esperar SUCCESS.
   Mientras el modo prueba está activo la clínica NO recibe correos reales.

### Resultado de la prueba final (Rosa, job `1b3ed4faf8324413`)

- Mejoró: ya no recomienda Toxina Botulínica ni Cellulite Shock; propone peelings tópicos,
  hidrofacial, microdermoabrasión, péptidos, masajes, exfoliación; Foto Facial queda con
  "requiere valoración médica previa por el marcapasos".
- Aviso nuevo visible en el pie del plan.
- Modo prueba retirado y redeploy `e54b8d79` en SUCCESS.

### Incidentes de la sesión

- En una sesión anterior se coló un envío online de Rosa con código viejo (job `c0b9536c671f4d97`).
  Esa ronda mandó 3 envíos reales a la clínica (ese, uno fallido por tokens y el bueno) y hubo
  en total 5 correos de prueba "PRUEBA ... (ficticia)" que la clínica puede borrar por ese nombre.
  En la cuenta de Gmail conectada aparecen 6 hilos de esos correos (copias CC); no se borraron.
- Los 2 correos de las pruebas de esta sesión (8-oct y 9-oct) llevan `[MODO PRUEBA]` y solo
  llegaron a isai.josue@gmail.com.

### Pendientes

1. **Alta, el plan aún expone cosas al paciente (sección 1, `SYS1`, `nota_medica`):**
   - "Notas Críticas" lista las exclusiones por warfarina/marcapasos y sugiere "evaluar si en
     algún momento es seguro suspender/ajustar anticoagulación". Nunca debe insinuar tocar
     medicación. Propuesta: la nota dice solo que el historial incluye condiciones que el
     médico debe evaluar antes de iniciar cualquier tratamiento.
   - Sigue usando "seguro/segura" en varios beneficios ("opción segura por no requerir
     punciones", "segura para su perfil de coagulación"). Reforzar la prohibición en el prompt y
     añadir un filtro en código que busque esas palabras y sugerencias de ajustar medicación.
2. **Filtro determinista en código** que cruce el plan generado con contraindicaciones del
   catálogo + banderas de medicamentos y quite/marque el tratamiento (no depender de que la IA
   obedezca).
3. **Revisor de IA separado, solo para el correo interno del médico**, con dos fuentes:
   "contraindicado según catálogo" y "precaución según criterio médico general (confirmar con
   el médico)". Cuesta una llamada extra por plan; vigilar tokens y tiempo (la sección 3 ya se
   cortó por tokens).
4. **Preguntas para la clínica (decisión médica):**
   - ¿Toxina Botulínica con anticoagulantes: excluir o "consultar al médico"? Hoy el catálogo no
     la contraindica; agregar "Anticoagulantes" a la Toxina y a otros inyectables.
   - ¿Cellulite Shock (X-Wave, ondas acústicas) es compatible con marcapasos?
   - ¿"Péptidos Rejuvenecedores" lleva aguja? El plan los presenta como tópicos pero el catálogo
     no lo indica (categoría Rejuvenecimiento Facial, contraindicaciones: alergias, infección).
   - Foto Facial (luz pulsada) con marcapasos: el plan dice que no usa corriente ni ultrasonido;
     confirmar.
   - Revisar el texto legal del pie (responsabilidad fuera de la clínica) con quien corresponda.
5. **Decisión de redacción:** el plan habla de la paciente en tercera persona ("Rosa", "su
   anticoagulante"); definir si debe ser segunda persona ("tú").
6. Convertir el script de prueba (Playwright + autofill) en una **suite de perfiles ficticios**
   antes de cada despliegue: warfarina, marcapasos, embarazo, isotretinoína, queloides.
7. Completar el catálogo: revisar las 34 fichas con contraindicaciones contra anticoagulantes y
   otras condiciones comunes.
8. Pendiente menor: `git pull` del clon local (se hizo) y revisar que `autofill-cuestionario.js`
   siga alineado con los campos del formulario tras el rediseño del 5-oct.

---

## 2026-09-27: Menú semanal (desayuno/almuerzo/cena) no siempre venía completo

### Cambio

La dueña de la clínica pidió que el plan generado siempre traiga el menú
semanal con desayuno, almuerzo y cena forzados para los 7 días — no debía
depender de que la IA "decidiera" incluirlos.

### Causa raíz

El prompt real que usa Claude en producción (`SYS2`, dentro de
`generar_plan_ia()`) ya traía el ejemplo JSON con la estructura correcta
(7 días × desayuno/almuerzo/cena/snack), pero **la sección `REGLAS:` no
decía nada sobre que el menú fuera obligatorio** — la IA solo tenía el
formato del ejemplo como guía implícita, sin instrucción textual que lo
exigiera.

Existía una frase que sí lo exigía — *"El menú semanal debe tener
comidas COMPLETAS y VARIADAS para cada día"* — pero vivía **únicamente
dentro de `_llamar_groq()`**, un prefijo que solo se antepone cuando se
usa el modelo Groq (testing). Claude, el modelo real de producción
(`window._modeloSel = 'claude'` hardcodeado), nunca veía esa instrucción.
Mismo patrón de bug que el de "Medicina Estética" del 22-sep: una regla
que existía en un lugar del código pero no en el prompt que realmente
corre en producción.

### Archivos modificados

- `app.py`, `SYS2` (prompt real de Claude): agrega a la sección `REGLAS:`
  ```
  El menu semanal es OBLIGATORIO: los 7 dias (Lunes a Domingo) deben
  tener desayuno, almuerzo y cena completos y especificos, nunca vacios
  ni genericos ("ver arriba", "igual que ayer", etc.), y variados entre
  si dia a dia. El snack es opcional segun el perfil.
  ```

### Validación end-to-end (envío real a producción)

Formulario de prueba enviado vía `agent-browser` directo contra
`https://metodo.centrocarvajal.com/formulario`, nombre marcado
`"PRUEBA MENU TEST - no es paciente real"`. Plan generado y descargado
directo desde la URL de Cloudinary que aparece en los logs del worker.

| Día | Desayuno | Almuerzo | Cena | Snack |
|---|---|---|---|---|
| Lunes a Domingo (7/7) | ✅ | ✅ | ✅ | ✅ (incluido igual, opcional) |

- 7 desayunos únicos, sin repetir entre días.
- Contenido específico y personalizado (ej. el desayuno del lunes
  considera el horario de la levotiroxina del perfil clínico simulado).
- Análisis clínico médico (`generar_analisis_medico`) y correo 2
  confirmados sin error — el análisis es una sección aparte del menú
  (diagnóstico/hallazgos/contraindicaciones), no repite las comidas.
- Confirmado por el usuario: el correo con el `.docx` llegó bien.

### Nota sobre alcance

El menú vive en `pilar1` del plan principal (`generar_plan_ia`, sección
`SYS2`), no en `generar_analisis_medico()` — son dos generaciones
separadas de Claude dentro del mismo worker.

---

## 2026-09-22 (tarde): Fix de priorización de Medicina Estética en el plan

### Cambio

La dueña de la clínica reportó que los planes generados traían pocos
tratamientos de "Medicina Estética" y demasiados de "estético general"
(Remodelación Corporal, Masajes, Rejuvenecimiento con Tecnología).

### Causa raíz

El prompt de `generar_plan_ia()` ya traía instrucciones fuertes para
priorizar Medicina Estética, y afirmaba literalmente: *"El catálogo
incluye el campo 'categoria' para cada tratamiento"* — pero
`_catalogo_a_texto()` (`app.py`) nunca incluía ese campo en el texto real
que recibe la IA. Cada línea del catálogo solo traía nombre, precios,
problemas, zonas, etc. La IA debía **adivinar** la categoría de cada
tratamiento por su nombre, sin ninguna señal explícita — la instrucción
de priorizar dependía de un dato que nunca llegaba.

Contexto agravante: el catálogo real tiene solo 8 de 34 tratamientos
(24%) en categoría "Medicina Estética"; el resto es Remodelación
Corporal, Rejuvenecimiento Facial, Masajes, Rejuvenecimiento con
Tecnología y Depilación IPL.

### Archivos modificados

- `app.py`, `_catalogo_a_texto()`: agrega `Categoria: {t.get('categoria','')}`
  a cada línea del catálogo que ve la IA.
- `app.py`, prompt `generar_plan_ia()`: refuerza la regla existente con una
  meta orientativa cuantitativa — "al menos la mitad de los tratamientos
  del plan deben ser categoría Medicina Estetica" — y aclara que el campo
  `"tipo"` de cada tratamiento recomendado debe basarse en el nuevo campo
  `Categoria:` visible en el catálogo, no en inferencia por nombre.

### Validación end-to-end (2 envíos reales a producción)

Se reenviaron dos formularios reales vía `agent-browser` directo sobre
`https://metodo.centrocarvajal.com/formulario` (no local), replicando
datos de pacientes reales ya existentes, para medir el efecto del fix
sobre planes generados de verdad con la API de Claude:

| Paciente | Tratamientos totales | Con badge "Medicina Estética" | % |
|---|---|---|---|
| Yasmina Carvajal | 13 | 7 | 54% |
| Glenda Amaya | 12 | 6 | 50% |

Antes del fix, la proporción dependía de que la IA acertara la categoría
por nombre sin ninguna guía explícita — con el catálogo sesgado 24%/76%
hacia estético general, el resultado tendía a reflejar ese sesgo del
catálogo en vez de la prioridad clínica pedida. Con el fix, ambos planes
superan el 50% pedido en el prompt, muy por encima del 24% base del
catálogo.

### Nota — mismo envío también confirmó dos fixes anteriores del mismo día

- **IMC en el plan (commit `cdcf229`, ver entrada propia abajo):** Yasmina
  llegó con estatura agregada (165 cm, antes vacía) → IMC 23.1 mostrado
  correctamente en el plan HTML. Glenda con sus datos originales
  (estatura 1.67, formato metros) → IMC 22.6, detectado y calculado bien
  por `_calcular_imc_robusto()`.
- **Análisis clínico médico (commit `4042dd0`, ver entrada de validación
  de campos abajo):** ambos planes trajeron el análisis clínico completo
  en el correo 2 y en el `.docx` adjunto, generado sin `TypeError`.

### Cómo se verificó (para referencia de próximas veces)

1. `railway link` con el CLI de Railway (ya autenticado como
   `isai.josue@gmail.com`) para leer `railway logs` en tiempo real y
   `railway status --json` para confirmar qué commit está realmente
   desplegado (el dashboard web también sirve para esto, pestaña
   "Deployments").
2. Envío real vía `agent-browser` (no local, no simulado) contra el
   dominio de producción, con nombre de prueba claramente marcado cuando
   aplica (`"PRUEBA TEST - no es paciente real"`), o datos reales cuando
   el usuario lo pidió explícitamente (Yasmina, Glenda).
3. Descarga del `.html` del plan final directo desde la URL de Cloudinary
   que aparece en los logs del worker (`[worker] Cloudinary plan: ...`),
   sin depender de que el correo ya haya llegado al cliente de mail local.
4. Conteo de `<span class="bim-badge-med">` en el HTML descargado para
   medir la proporción real de tratamientos Medicina Estética vs total.

---

## 2026-09-22: Validación de campos críticos + fix de análisis médico

### Cambio

El formulario ahora bloquea el envío (`submitForm()`) si falta alguno de 42
campos visibles marcados como críticos para el análisis clínico y la
generación del plan: datos personales básicos, estatura/peso, condición
médica general, hábitos (fuma/alcohol/medicamentos), síntomas digestivos
visibles, alergias (medicamentos/alimentos/otro), tipo de piel, historial
estético, áreas a tratar, prioridad, satisfacción, actividad física y
antecedentes familiares — con sus detalles condicionales (ej. "si Sí,
describa") también obligatorios cuando aplica.

Antes de esto, casi ningún asterisco (`*`) del formulario bloqueaba nada —
solo era decorativo. Esto permitía enviar el formulario con campos vacíos
que rompían el pipeline en silencio.

### Caso real que motivó el fix

Paciente Yasmina Carvajal (22-sep-2026): dejó "Estatura" vacía. Efecto:
- El IMC no pudo calcularse en ningún punto del pipeline (correcto, sin
  estatura no hay IMC posible — no era el bug, era dato faltante).
- **Bug real:** `generar_analisis_medico()` (`app.py` línea 2066) hacía
  `data.get('estatura','') + ' cm'`. Como `_mapear_formulario` guarda
  `estatura: est or None` cuando el campo llega vacío, y `.get(key,'')`
  NO aplica el default cuando la clave existe con valor `None` (solo
  cuando la clave falta), esto era `None + ' cm'` → `TypeError`. El
  worker capturaba la excepción en silencio (línea 2662,
  `except Exception as e: print(...)`) y el análisis clínico completo
  se perdía sin que nadie se enterara.

### Archivos modificados

- `app.py`: `(data.get('estatura') or '') + ' cm'` y análogo para peso —
  cubre `None`, `''` y clave ausente.
- `formulario-produccion.html`: helpers `ynRespondida`, `radioRespondido`,
  `scaleRespondida`, `checkGrupoRespondido`; función
  `validarCamposObligatorios()` con 42 checks explícitos; enganchada en
  `submitForm()` antes del check de consentimientos. Id nuevo
  `areas-faciales-grid` para localizar el check-grid de áreas faciales
  sin depender del orden del DOM.

### Bug encontrado durante verificación

El check de "¿Sufre de alguna enfermedad?" usaba `ynRespondida()`
(pensado para `.yn-row`/`toggleYN`), pero ese campo específico es un
`radio-item` con `name="enfermedad"` — patrón distinto al resto de
preguntas Sí/No del formulario. Corregido a `radioRespondido('enfermedad')`.

También se confirmó (no corregido, fuera de alcance) un bug preexistente
en `autofill-cuestionario.js`: `clickYN('Consume alcohol', 'Ocasionalmente')`
nunca marca nada porque `clickYN` busca un botón con ese texto exacto, pero
los botones del yn-row son solo "Sí"/"No" — la frecuencia es un campo
separado. El autofill deja "Consume alcohol" sin responder.

### Validación

- Envío vacío bloquea en el Paso 1 con mensaje del primer campo faltante.
- Autofill completo + 1 corrección manual (por el bug de alcohol arriba)
  pasa la validación (`{"ok":true}`).
- Detalle condicional (enfermedad=Sí sin descripción) bloquea correctamente.
- Campos en bloques ocultos (Cédula, Dirección, etc.) no bloquean.
- Pipeline backend (`_mapear_formulario`, concatenación de
  `generar_analisis_medico`) sin excepción con estatura/peso presentes.

### Nota sobre alcance

Esta validación se aplicó sobre la estructura de 9 pasos que está en
producción. El rediseño de eficiencia (14 selects, 7 pasos, condiciones
por sexo) sigue en una rama separada sin pushear — al fusionarse, esta
validación debe revisarse contra la nueva estructura de pasos (los
`stepId` de `goToStep()` cambian, y Alergias pasa a vivir dentro de
"Condición Actual" en vez de tener panel propio).

---

## 2026-09-22 (mañana): IMC mostraba "No registrado" en el plan generado

### Cambio

`render_plan()` (`app.py`) recalcula el IMC al momento de armar el plan
HTML final, con un fallback pensado para usar el IMC ya calculado antes
en `_mapear_formulario()` si el recálculo fallara:

```python
imc_final = _calcular_imc_robusto(d.get('peso'), d.get('estatura')) or d.get('imc', 'N/A')
```

### Causa raíz

`_calcular_imc_robusto()` **nunca devuelve un valor falsy**: su ruta de
error es el string `'No registrado'`, que Python evalúa como `True`. El
`or` de la línea de arriba nunca se activaba — sin importar si el
recálculo fallaba, `imc_final` quedaba literalmente en el string
`'No registrado'`, ignorando el fallback a `d.get('imc', 'N/A')` que sí
podía tener el valor correcto.

Esto pasaba en la práctica cuando `render_plan()` recibía
`d['estatura']`/`d['peso']` como `None` — lo cual ocurre porque
`_mapear_formulario()` los guarda como `est or None` / `pes or None`
cuando el campo llega vacío del formulario (y, antes del fix de
validación de campos de esa misma tarde, no había ningún bloqueo que
impidiera enviar el formulario sin estatura).

### Archivos modificados

- `app.py`, `render_plan()`: reemplaza el `or` implícito por una
  comparación explícita contra el string `'No registrado'`:
  ```python
  _imc_recalc = _calcular_imc_robusto(d.get('peso'), d.get('estatura'))
  imc_final = _imc_recalc if _imc_recalc != 'No registrado' else d.get('imc', 'N/A')
  ```

### Caso real que motivó el fix

Paciente Yasmina Carvajal (22-sep-2026, envío original): dejó "Estatura"
vacía → el plan mostraba "No registrado" en vez de un número. Ver
también la entrada "Validación de campos críticos" (abajo) para el bug
relacionado que además hacía perder el análisis clínico completo en el
mismo caso.

### Validación

Reproducción directa en consola con los 3 casos relevantes
(estatura/peso `None` con IMC ya guardado, estatura/peso válidos,
estatura/peso `None` sin IMC guardado) — los 3 dieron el resultado
esperado tras el fix. Confirmado en producción real el mismo día con el
reenvío de Yasmina (ver arriba): IMC 23.1 mostrado correctamente.

---

## 2026-09-08: Rediseño de eficiencia del formulario clínico

### Cambio

14 campos de opción única convertidos de grupos de botones/escalas a listas
desplegables `<select>`: Sexo, Horario laboral, Nº de hijos, ¿Cómo nos
conociste? (Paso 1); frecuencia de fuma/alcohol, horas y calidad de sueño,
nivel de estrés (Paso 2); frecuencia de dulces, comidas/día (Paso 4); tipo de
piel (Paso 6); satisfacción (Paso 9); actividad física (Paso 10).

- Sección "Condiciones hormonales" ahora se muestra según el sexo elegido
  (Femenino → 6 preguntas; Masculino → solo Andropausia; sin sexo elegido →
  oculta). Campo `andropausia` conectado de cero (collectData →
  `_mapear_formulario` → docx).
- Frecuencia de fuma/alcohol: el `<select>` aparece solo si se responde "Sí"
  (función `toggleFrec`).
- "Nivel de estrés" dejó de tener subsección propia; el campo vive dentro de
  "Hábitos de sueño".
- Eliminada la pregunta duplicada "¿En su familia hay historia de alguna
  enfermedad relevante?" (Paso 10) — estaba huérfana (no se recolectaba). La
  subsección pasó a llamarse "Contraindicaciones".
- Layout de 2 columnas en el Paso 1 aprovechando el espacio liberado
  ("¿Cómo nos conociste?" movido al grid principal).
- Pasos "Intolerancias Alimentarias" y "Preferencias Alimentarias" unificados
  en un solo paso "Alimentación y Digestión". El paso de Preferencias había
  quedado con casi todo oculto (solo comidas/día + observaciones visibles).
  El panel `step-4` se eliminó del HTML.
- Paso "Alergias y Sensibilidades" (solo 3 preguntas visibles) movido como
  subsección al final del paso "Condición Actual" (`step-2`). El panel
  `step-5` se eliminó del HTML.
- Con ambas fusiones el formulario pasó de 9 a 7 pasos navegables (`stepIds`,
  `total` y contador actualizados). `collectData()` lee alergias por id, no
  por panel, así que el movimiento no afectó el pipeline.
- Ronda previa (mismo día): ocultados Cédula/Pasaporte, Dirección de
  residencia, Contacto de Emergencia y Edad; Fecha de nacimiento pasó a
  obligatoria; la edad se calcula de la fecha de nacimiento.

### Archivos modificados

- `formulario-produccion.html`: CSS `select:required:invalid`, HTML de los 14
  campos, `collectData()`, listeners de sexo/fuma/alcohol/horario, función
  `toggleFrec`, eliminada subsección "Nivel de estrés" y yn-row duplicado.
- `app.py`: campo `andropausia` en `_mapear_formulario` (~línea 2874) y en
  `generar_docx_cuestionario` (`_fila('andropausia', ...)` tras perimenopausia).
- `autofill-cuestionario.js` / `bookmarklet-cuestionario.js`: helper
  `setSelect()` + reemplazo de `clickRadio`/`clickScale` por los 14 campos;
  quitadas llamadas a campos ya ocultos.

### Reversión

- Backup: `formulario-produccion.html.bak` (commit `cb52373`).
- Tag: `pre-rediseno-formulario`.
- Revertir HTML: `git checkout pre-rediseno-formulario -- formulario-produccion.html`
  (el `.bak` ya incluye los 5 campos ocultos de la ronda previa).
- Revertir `app.py`: quitar manualmente las 2 líneas de `andropausia`.
- Borrar `formulario-produccion.html.bak` una vez validado en producción.

### Detalle técnico

- El backend recibe los mismos strings que antes: un `<select>` con `<option>`
  de texto idéntico al label del radio produce el mismo valor. Solo
  `andropausia` es nuevo.
- Bug preexistente corregido de paso: `collectData().alcohol` leía la pregunta
  "Consume alcohol" del panel `step-4` (Preferencias Alimentarias), donde no
  existe → siempre devolvía "No". Ahora la lee de `step-2` (Condición Actual).
- Funciones `toggleScale`/`getScaleValue` y CSS `.scale-*` quedan inertes (sin
  uso) pero no se eliminan.

### Validación

- Server local + agent-browser: los 14 selects renderizan con las opciones
  correctas; Sexo condiciona la sección hormonal en ambas direcciones;
  Fuma/Alcohol muestran el select de frecuencia solo al responder "Sí";
  Horario = Otro muestra el campo libre.
- Pipeline backend con el payload real de `collectData()`:
  `_mapear_formulario` (64 claves), `_datos_paciente` (1373 chars) y
  `generar_docx_cuestionario` corren sin `KeyError`. La fila `andropausia`
  aparece en el `.docx` con el valor elegido.
- `sexo`, `numHijos`, `pielTipo`, `nivelEstres`, `satisfaccion`, `actFisica`,
  `comoConociste`, `horarioLaboral`, `sueno` producen los mismos strings que
  la versión anterior.

---

---

## 2026-08-31: Costo mensual estimado y prioridad a Medicina Estética

### Cambio

La sección de tratamientos del plan personalizado ahora muestra el **costo mensual estimado** como la cifra principal de inversión, en lugar de resaltar el total anual.

### Archivos modificados

- `app.py` (~línea 3447): prompt `SYS3` actualizado para pedir a la IA:
  - Campo `costo_mensual_estimado` calculado como `total_anual / 12`.
  - Campo `tipo` por tratamiento (`Medicina Estética` o `Estético`).
  - Priorizar tratamientos de la categoría **Medicina Estética** del catálogo cuando el perfil clínico lo justifique.
- `app.py` (~línea 3609): estilos CSS nuevos para el recuadro de costo mensual y el badge "Medicina Estética".
- `app.py` (~línea 3888): plantilla HTML reemplaza el recuadro "Inversión Total del Plan" por "Costo mensual estimado para tu rutina personalizada ... / mes" con el total anual como referencia secundaria.
- `app.py` (~línea 4057): `render_plan()` carga el catálogo, detecta tratamientos de Medicina Estética por nombre/categoría, agrega el badge y calcula el costo mensual como fallback si la IA no lo devuelve.

### Detalle técnico

- El catálogo `catalogo_tratamientos.json` ya contiene el campo `categoria`; no requirió cambios.
- Si la IA no devuelve `costo_mensual_estimado`, el backend lo calcula como `total_anual / 12`.
- El total anual sigue visible en letra pequeña debajo del costo mensual.

### Validación

- Generar plan de prueba (preferiblemente con `groq` por costo) y verificar que `pilar5` incluya `costo_mensual_estimado`.
- Confirmar visualmente el badge "Medicina Estética" en tratamientos correspondientes.
- Confirmar que el fallback funciona si el campo está ausente.

---

## Diseño 2026-08-08: Reducción de campos del formulario según revisión del cliente

### Contexto

El 31 de julio de 2026 se envió al cliente un email de "Revisión de campos" (`/formulario-seleccion`) listando 150 preguntas del formulario clínico de 11 pasos (`formulario-produccion.html`), cada una marcada **Mantener** (80) o **Quitar** (70). Este documento es el diseño aprobado para aplicar esa decisión al sistema completo, no solo al HTML.

### Alcance

1. **Ocultar (no eliminar) los 70 campos "Quitar"** en `formulario-produccion.html` mediante `display:none` en su contenedor (label + input + cualquier detalle condicional). El markup y JS quedan en el archivo, inertes.
2. **`collectData()` (JS)** deja de leer/enviar los campos ocultados que hoy sí viajan en el payload — evita enviar datos fantasma.
3. **`_mapear_formulario` (`app.py` ~2594)** deja de leer las claves de los campos ocultados que hoy sí se procesaban.
4. **`_datos_paciente()` (`app.py` ~3198-3232)**, el resumen que se inyecta al prompt de la IA: se eliminan las líneas del f-string correspondientes a campos "Quitar" que hoy sí llegaban al LLM. Evita `KeyError` por clave faltante en `d` y evita ruido/huecos en el prompt.
5. **`generar_docx_cuestionario` (`app.py` ~1941)**: se eliminan las llamadas `_fila(...)` de los campos "Quitar" que hoy se imprimían en el Word.
6. **Validación de envío** (`submitForm`, checks de toggles/consentimientos obligatorios, ~línea 1521): se ajustan los selectores para excluir elementos `display:none` de la validación obligatoria — un campo oculto no puede bloquear el envío pidiendo que se marque.

### Bugs preexistentes a corregir en la misma pasada (hallados durante la exploración, no relacionados con la selección de campos pero deben quedar bien porque tocan campos que permanecen "Mantener")

1. `pielProblemas` en `_mapear_formulario` (línea 2883) lee `areasFaciales` en vez de los checkboxes reales del step 6 (piel). Corregir a leer el campo correcto — afecta Inflamación/Brotes, Pigmentación, Envejecimiento cutáneo (quedan "Mantener").
2. Los 5 checkboxes de consentimiento se escriben siempre como "Acepto" fijo en el docx (línea 2617-2621), sin leer el estado real. Corregir para reflejar el valor real marcado.
3. `infeccionesDet` / `dispositivosDet` se leen en el docx (líneas 2519, 2521) pero nunca se generan en `_mapear_formulario` — siempre vacíos. Conectar a los campos reales `infeccionesCutaneas` / `dispositivosMedicos`, que ya se capturan y quedan "Mantener".
4. `_fila('tratamiento_otro', 'NO')` hardcodeado (línea 2596), ignora si el paciente marcó "Otro tratamiento estético" real. Corregir para leer el dato real.
5. `_fila('entiende_sesiones', 'SÍ')` hardcodeado (línea 2613) y el campo "¿Entiende que pueden necesitarse múltiples sesiones?" no está conectado en absoluto (ni en `collectData()`). Quedó marcado "Mantener" en la revisión — conectar de cero: recolectar en JS, mapear en `_mapear_formulario`, leer valor real en docx.

### Fuera de alcance

- `parsear_cuestionario` (ruta alterna de importar cuestionario en texto) — no se toca salvo que comparta código directo con `_mapear_formulario`.
- `prompt_carvajal.txt` — confirmado que no se carga en runtime (el prompt real está hardcodeado inline en `generar_plan_ia`, `SYS1`/`SYS2`/`SYS3`). No requiere cambios.
- No se reorganiza ni modulariza `app.py` (sigue monolítico, por convención documentada en README.md raíz).

### Verificación (manual, no hay test suite automatizado en el repo)

1. Local con `GROQ_KEY` (modelo barato para pruebas, por convención del proyecto).
2. `/formulario`: confirmar visualmente que los 70 campos "Quitar" no aparecen y los 80 "Mantener" sí.
3. Autofill de consola o llenado manual → `submitForm()` sin bloqueo de validación por campos ocultos.
4. Revisar payload de red — confirmar que no viaje ningún campo oculto.
5. Revisar `.docx` generado — sin filas de campos quitados, con los 5 bugs corregidos.
6. Revisar plan HTML generado por IA — sin `KeyError`, sin referencias a campos que ya no se recolectan.

### Mapeo completo campo → código

Ver detalle exhaustivo (tabla por sección: id HTML, variable en `_mapear_formulario`, uso en docx, uso en prompt IA, uso en plantilla) generado durante la exploración previa a este diseño — referenciado en la sesión de Claude Code del 2026-08-08. Resumen de riesgo:

- **Seguros de ocultar sin tocar `app.py`** (ya huérfanos hoy — no llegan a ningún lado): toda la sección Evaluación Capilar (Step 8), "¿Trabaja actualmente?", "¿Con quién vive?", "Familiares en casa", "¿Cuenta con ayuda en casa?", "Tipo de apoyo recibido", 8 de 14 preguntas de intolerancias, "Frecuencia consumo dulces", "Cuántas comidas al día", "Grasas saludables que consume", "¿A qué hora del día?" (baño), "¿Utiliza medicamento para dormir?", "¿Trabaja turnos nocturnos?", "Andropausia", "Otros problemas piel".
- **Requieren tocar `_mapear_formulario` + docx**: prácticamente todos los campos "Quitar" de Datos Personales, Condición Actual, Alergias, Historial Estético (con fecha/zona), Objetivos, Estilo de Vida/Solar/Rutina.
- **Requieren tocar además `_datos_paciente()`** (afecta el prompt de la IA): nombre, edad, sexo, ocupación, horario laboral, act. laboral, estatura/peso, pielTipo/pielProblemas, rutina mañana/noche, productos, solar/SPF, actFisica, sueño, fuma, alcohol, condicionSistemica, condiciones, medicamentos, cirugías, alergias, contraindications, áreas faciales/corporales, prioridad, expectativas, satisfacción, historial estético, intolerancias, preferencias alimentarias, notas alimentación, número hijos, nivel estrés — de estos, revisar cuáles quedaron "Quitar" y limpiar su línea del f-string.
- **Requieren tocar `render_plan`/plantillas Jinja** solo si se elimina: nombre, edad, ocupación, fecha, estatura/peso (IMC), condicionSistemica, satisfacción — ninguno de estos está marcado "Quitar", así que las plantillas no requieren cambios.

## Fix 2026-06-19: Precio EXILIS Abdomen + Totales de planes en $\$0$

### 1. Precio EXILIS Abdomen

**Problema reportado:** El precio del tratamiento **EXILIS Abdomen** era incorrecto tanto en la lista pública como en el catálogo que consume la IA para generar planes.

| Ubicacion | Anterior | Corregido |
|-----------|----------|-----------|
| Pagina publica `/precios` | `$2,000.00` | `$1,000.00` |
| Catalogo del LLM (`SYS3` en `app.py:3279`) | `$2000` | `$1000` |

**Commits:**
- `a6a06d7` — Fix: precio EXILIS Abdomen 2000→1000 (pagina publica)
- `3f892e6` — Fix: precio EXILIS en catalogo LLM 2000→1000

**Despliegue:** Auto-deploy via Railway al hacer push a `main`.

---

### 2. Planes generados con inversion total `$0`

**Problema reportado:** Los planes personalizados generados por IA mostraban **$0** en el recuadro "Inversión Total del Plan" y solo traían **3 bimestres** en vez de **6**.

**Caso de ejemplo:** Plan de Ubaldo Joel Henriquez Rios (19-jun-2026) mostro:
- Bimestres 1, 2, 3 con inversiones correctas
- Pagina 7: bimestres 5-6 vacios
- Total anual: `$0`

**Causa raiz (3 problemas):**

1. **Campo `total_anual` ausente del ejemplo JSON del prompt.**
   El prompt de la fase 3/3 (`SYS3` en `app.py:~3354`) instruia al LLM: *"total bimestre = suma real inversiones. total_anual = suma bimestres"*, pero el **ejemplo JSON** que sirve de plantilla no incluia la clave `"total_anual"`. La IA (Claude) sigue el formato del ejemplo literalmente, por lo que omitia ese campo. En el renderer (`app.py:3981`) al hacer `p5.get('total_anual', 0)` obtenia `0`.

2. **Ejemplo JSON solo mostraba 3 bimestres.**
   La plantilla del prompt definia `bimestres` como un arreglo de 3 elementos. La IA copiaba ese patron y generaba solo 3 bimestres, no los 6 que corresponden a un plan de 12 meses.

3. **Logica `half` forzaba 4 bimestres en la pagina 6.**
   En `render_plan()` (`app.py:3963`):
   ```python
   half = max(4, len(bimestres) // 2 + len(bimestres) % 2)
   ```
   Con 3 bimestres generados, `max(4, 2)` = `4`. Esto colocaba los 3 bimestres en la pagina 6 (`bimestres[:4]`) y dejaba la pagina 7 (`bimestres[4:]`) **vacía**. El usuario veia el titulo "Bimestres 5-6" sin contenido.

**Correcciones aplicadas:**

| Archivo | Linea | Cambio |
|---------|-------|--------|
| `app.py` | `~3354` | Ejemplo JSON de `SYS3` ahora incluye **6 bimestres** y `"total_anual": 0000` |
| `app.py` | `3963` | `half` cambiado a `(len(bimestres) + 1) // 2` para dividir equitativamente sin forzar 4 |

**Commit:** `5d0f54d` — Fix: prompt pilar5 ahora incluye 6 bimestres + total_anual; half render sin forzar 4

**Validacion:** Proximo plan generado deberia mostrar:
- 6 bimestres consecutivos
- Totales por bimestre reales
- Total anual = suma real de los 6 bimestres (no $0)

---

## Estado general

- **Commit actual:** `26bbe55` (incluye autofill script adicional)
- **Deploy:** Railway, auto-deploy en push a `main`
- **URL produccion:** https://metodo.centrocarvajal.com
- **Repo:** `git@github.com:lsaijr/carvajal-metodo.git`

---

*Documento generado el 19 de junio de 2026.*

## 2026-11-27 — Prueba en InMotion (Passenger): NO migrado

Se montó la app en InMotion (`~/metodo-app`, Python 3.12, `passenger_wsgi.py`, rama local `inmotion-jobs-archivo` 67f961d con el estado de los trabajos en archivos). La prueba de punta a punta con `MAIL_TEST_ONLY` falló: Passenger apaga el proceso tras ~5 min sin peticiones y mata el hilo `worker`, así que el plan se quedó en la sección 2/3. También `reporte_sessions` y `reset_tokens` viven en memoria y se perderían en cada apagado. Para migrar: lanzar `worker` en un proceso aparte (doble fork + setsid) cuando corra en Passenger, y pasar esas sesiones a JWT o archivos. Mientras tanto Método sigue en Railway y el DNS de `metodo` no se tocó.

## 2026-11-29 — InMotion: plan en proceso aparte (WORKER_MODE=process)

- `_lanzar_worker`: con `WORKER_MODE=process` el plan corre en `run_job.py`, lanzado con `start_new_session=True` (setsid). Sin la variable (Railway) sigue en hilo.
- `reset_tokens` y `reporte_sessions` ya no viven en memoria: JWT firmados (el de reset incluye huella del hash de la contraseña → uso único).
- Prueba en InMotion: job 1e365ed6cebf403e completo (correo 2 enviado, modo prueba). Job 6b448c0abd8945bd: se detuvo la app (`cloudlinux-selector stop`) en la sección 1 y el proceso siguió vivo hasta la sección 2; falló por JSON inválido de Claude en la llamada 2 (problema aparte, no del hosting). Log de cada job en `jobs/<id>.log`.
- Mismo día: si Claude devuelve JSON mal armado, `_llamar_claude` repite la llamada hasta 2 veces; si el plan falla igual, el worker ahora manda el correo de error con botón "Regenerar" (antes no avisaba). Probado con simulación en el servidor y con job real 903c900601624f94: app detenida a mitad del plan, plan completo y correo enviado.

## 2026-11-29 — Migración de metodo.centrocarvajal.com a InMotion

- DNS `metodo`: CNAME u00ndo8v.up.railway.app → A 198.46.91.168 (proxy). Volver atrás: restaurar el CNAME en Cloudflare (Railway sigue encendido).
- Quitado `MAIL_TEST_ONLY` en la app de InMotion: los correos van a la clínica.
- Cron de visita cada 5 min a https://metodo.centrocarvajal.com/.
- Caché nginx de InMotion: cacheaba `/status` (el formulario se quedaba en "Procesando...") y páginas del panel. Se puso `pass_all: true` y `cache_honor_cc: true` en `~/.imh/nginx/metodocc_*.yml` (respaldo `~/metodo_nginx_backup.yml`). Tardó ~45 min en aplicarse (se aplicó tras `uapi SSL start_autossl_check`); mientras tanto el DNS volvió a Railway.
- Código: `after_request` manda `Cache-Control: no-store` (salvo /static/) y todas las consultas a `/status` llevan `&t=Date.now()` y `cache:'no-store'`.

## 2026-11-29 — Registro de pacientes en MySQL y documento de identidad

- Base `n795459_metodo` en InMotion (MariaDB 10.11). Credenciales en las variables `DB_HOST/DB_NAME/DB_USER/DB_PASS` de la app (sin ellas, como en Railway, no se guarda nada y todo sigue igual).
- `db_pacientes.py`: tablas `pacientes`, `documentos`, `evaluaciones` (se crean solas). El worker registra la evaluación al empezar y la actualiza al terminar (listo/error, link del plan). Regenerar desde el panel reutiliza la evaluación de la misma sesión.
- Asociación: por documento normalizado (tipo + país + número; cédula sin ceros a la izquierda). Documento nuevo con celular/correo de un paciente existente → paciente nuevo con `posible_duplicado_de`. Sin documento → por celular (últimos 8 dígitos) o correo.
- `formulario-produccion.html` (el que sirve /formulario): tipo de documento (cédula / carné de residente / pasaporte), número y país del pasaporte; cédula validada (8-123-456, E-, N-, PE-, AV, PI) con aviso que se puede confirmar. Nuevo consentimiento "Tratamiento de mis datos" (Ley 81 de 2019), guardado como fecha en `consentimiento_datos`.
- Logo roto: las páginas y plantillas usaban centrocarvajal.com/wp-content (404 desde que el front es Next.js); ahora cms.centrocarvajal.com.
- Nota: `formulario.html` NO es el formulario en vivo; el de producción es `formulario-produccion.html`.

## 2026-11-30 — Respaldo de la base de pacientes

- Servidor: `~/bin/respaldo-metodo.sh` (cron diario 3:15) → `~/backups/metodo/metodo-AAAAMMDD-HHMM.sql.gz`, guarda 30. Credenciales en `~/.metodo-db.cnf` (600). Fallos en `~/backups/metodo/errores.log`.
- Mac: LaunchAgent `com.centrocarvajal.respaldo-metodo` (lunes 10:00, corre al despertar si la Mac estaba dormida) ejecuta `~/bin/traer-respaldo-metodo.sh` → `~/Backups/InMotion/metodo-db/`, guarda 12. Registro en `traer.log`.
- Restaurar: `gunzip -c archivo.sql.gz | mysql --defaults-extra-file=~/.metodo-db.cnf n795459_metodo`.
