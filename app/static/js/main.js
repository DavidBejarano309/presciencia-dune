/* =====================================================================
   SISTEMA DE PRESCIENCIA — DUNE
   Frontend JS — Todas las llamadas a la API Flask
   ===================================================================== */

const API = '';  // same-origin

// ── UTILS ──────────────────────────────────────────────────────────────
function toast(msg, type = 'info') {
  const c = document.getElementById('toast-container');
  const t = document.createElement('div');
  t.className = `toast ${type}`;
  t.textContent = msg;
  c.appendChild(t);
  setTimeout(() => {
    t.classList.add('removing');
    setTimeout(() => t.remove(), 320);
  }, 3800);
}

async function apiFetch(path, opts = {}) {
  const res = await fetch(API + path, {
    headers: { 'Content-Type': 'application/json', ...opts.headers },
    ...opts
  });
  const data = await res.json();
  return { ok: res.ok, status: res.status, data };
}

function fmtNum(n) {
  if (n == null) return '—';
  const x = Number(n);
  if (x >= 1e9)  return (x / 1e9).toFixed(1) + 'B';
  if (x >= 1e6)  return (x / 1e6).toFixed(1) + 'M';
  if (x >= 1e3)  return (x / 1e3).toFixed(1) + 'K';
  return String(x);
}

function riskDots(riesgo) {
  let html = '<div class="risk-bar"><div class="risk-dots">';
  for (let i = 1; i <= 10; i++) {
    const cls = i <= riesgo ? (riesgo >= 9 ? 'critical' : 'filled') : 'empty';
    html += `<div class="risk-dot ${cls}"></div>`;
  }
  html += `</div><span class="risk-num">${riesgo}</span></div>`;
  return html;
}

function labelClasif(c) {
  const map = {
    'Alto Secreto': 'label-secreto',
    'Confidencial': 'label-confidencial',
    'Reservado':    'label-reservado'
  };
  return `<span class="td-label ${map[c] || ''}">${c || '—'}</span>`;
}

function labelEstado(e) {
  const cls = e === 'Vivo' ? 'label-vivo' : (e === 'Muerto' ? 'label-muerto' : '');
  return `<span class="td-label ${cls}">${e}</span>`;
}

// ── CLOCK ───────────────────────────────────────────────────────────────
function updateClock() {
  const d = new Date();
  const t = d.toLocaleTimeString('es-CO', { hour12: false });
  const dt = d.toLocaleDateString('es-CO', { day: '2-digit', month: 'short', year: 'numeric' });
  document.getElementById('imperial-time').textContent = `${dt}  ${t}`;
}
setInterval(updateClock, 1000);
updateClock();

// ── NAVIGATION ──────────────────────────────────────────────────────────
const SECTION_META = {
  dashboard:   { title: 'Estado del Imperio',          desc: 'Informe de inteligencia global del Sistema de Presciencia' },
  casas:       { title: 'Casas Nobiliarias',           desc: 'Registro de poder, tropas y produccion de especia por Casa' },
  planetas:    { title: 'Control Planetario',          desc: 'Distribucion de dominio sobre los planetas del Imperio Conocido' },
  personajes:  { title: 'Personajes del Imperio',      desc: 'Individuos de interes para el Sistema de Presciencia' },
  reportes:    { title: 'Reportes de Inteligencia',    desc: 'Datos combinados de PostgreSQL y MongoDB' },
  predicciones:{ title: 'Predicciones',                desc: 'Proyecciones generadas por triggers y stored procedures' },
  acciones:    { title: 'Accion de Personaje',         desc: 'Ejecucion de sp_registrar_accion_personaje()' },
  transferir:  { title: 'Transferencia Planetaria',    desc: 'Ejecucion de sp_transferir_control_planeta()' },
  ejercito:    { title: 'Ejercito y Produccion',       desc: 'Registro de snapshots con evaluacion de triggers' },
};

let currentSection = 'dashboard';

document.querySelectorAll('.nav-item').forEach(link => {
  link.addEventListener('click', e => {
    e.preventDefault();
    const section = link.dataset.section;
    navigateTo(section);
  });
});

function navigateTo(section) {
  currentSection = section;

  document.querySelectorAll('.nav-item').forEach(l => l.classList.remove('active'));
  document.querySelector(`[data-section="${section}"]`)?.classList.add('active');

  document.querySelectorAll('.section').forEach(s => s.classList.remove('active'));
  document.getElementById(`section-${section}`)?.classList.add('active');

  const meta = SECTION_META[section] || {};
  document.getElementById('breadcrumb').textContent = meta.title || section;
  document.getElementById('topbar-meta').textContent = meta.desc || '';

  loadSection(section);
}

document.getElementById('refresh-btn').addEventListener('click', () => {
  const btn = document.getElementById('refresh-btn');
  btn.classList.add('spinning');
  setTimeout(() => btn.classList.remove('spinning'), 800);
  loadSection(currentSection);
});

// ── SECTION LOADERS ─────────────────────────────────────────────────────
function loadSection(section) {
  switch (section) {
    case 'dashboard':    loadDashboard();    break;
    case 'casas':        loadCasas();        break;
    case 'planetas':     loadPlanetas();     break;
    case 'personajes':   loadPersonajes();   break;
    case 'reportes':     loadReportes();     break;
    case 'predicciones': loadPredicciones(); break;
    case 'acciones':     loadAcciones();     break;
    case 'transferir':   loadTransferir();   break;
    case 'ejercito':     loadEjercito();     break;
  }
}

// ── DASHBOARD ───────────────────────────────────────────────────────────
async function loadDashboard() {
  const r = await apiFetch('/api/imperio/informe');
  if (!r.ok) { toast('Error cargando informe del Imperio', 'error'); return; }
  const d = r.data.data;

  // Stats
  const pgStats = d.estadisticas_postgresql;
  const mgStats = d.estadisticas_mongodb;

  document.querySelectorAll('.stat-card').forEach(card => {
    const key = card.dataset.key;
    const val = pgStats[key] ?? mgStats[key];
    const el = card.querySelector('.stat-value');
    if (el) {
      el.classList.remove('loading');
      el.textContent = val != null
        ? (key === 'precision_media_sistema' ? `${val}%` : fmtNum(val))
        : '—';
    }
  });

  // Casas activas
  const casasEl = document.getElementById('dashboard-casas');
  casasEl.innerHTML = d.casas_activas.map(c => `
    <div class="casa-row">
      <div class="casa-row-name">${c.nombre}</div>
      <div class="casa-row-bars">
        <div class="mini-bar-row">
          <span class="mini-bar-label">PODER POL.</span>
          <div class="mini-bar-track"><div class="mini-bar-fill" style="width:${c.poder_politico}%"></div></div>
          <span class="mini-bar-val">${c.poder_politico}</span>
        </div>
        <div class="mini-bar-row">
          <span class="mini-bar-label">DESCONF.</span>
          <div class="mini-bar-track"><div class="mini-bar-fill danger" style="width:${c.nivel_desconfianza}%"></div></div>
          <span class="mini-bar-val">${c.nivel_desconfianza}</span>
        </div>
      </div>
      <div>
        <div style="font-family:'Share Tech Mono',monospace;font-size:.58rem;color:var(--text-dim);letter-spacing:.06em">TROPAS</div>
        <div style="font-family:'Cinzel',serif;font-size:.9rem;color:var(--spice-gold)">${fmtNum(c.tropas_actuales)}</div>
      </div>
    </div>`).join('');

  // Alertas criticas
  const alertasEl = document.getElementById('dashboard-alertas');
  if (d.alertas_criticas.length === 0) {
    alertasEl.innerHTML = '<div class="empty-state">Sin alertas criticas activas</div>';
  } else {
    alertasEl.innerHTML = d.alertas_criticas.map(a => `
      <div class="alerta-item">
        <div class="alerta-risk">${a.riesgo}</div>
        <div class="alerta-content">
          <div class="alerta-tipo">${a.tipo}</div>
          <div class="alerta-casa">${a.casa} · ${a.fecha}</div>
        </div>
      </div>`).join('');
  }

  // Ranking
  loadRanking();
}

async function loadRanking() {
  const r = await apiFetch('/api/imperio/ranking/riesgo');
  if (!r.ok) return;
  const el = document.getElementById('dashboard-ranking');
  el.innerHTML = r.data.data.map((row, i) => `
    <div class="ranking-row">
      <div class="ranking-num">${String(i + 1).padStart(2, '0')}</div>
      <div class="ranking-name">${row.nombre}</div>
      <div class="ranking-stats">
        <div class="ranking-stat">
          <span class="ranking-stat-val">${row.nivel_desconfianza}</span>
          <span class="ranking-stat-label">DESCONF.</span>
        </div>
        <div class="ranking-stat">
          <span class="ranking-stat-val">${row.predicciones_activas || 0}</span>
          <span class="ranking-stat-label">ALERTAS</span>
        </div>
        <div class="ranking-stat">
          <span class="ranking-stat-val">${row.riesgo_max_activo || '—'}</span>
          <span class="ranking-stat-label">RIESGO MAX</span>
        </div>
      </div>
    </div>`).join('');
}

// ── CASAS ───────────────────────────────────────────────────────────────
let casasData = [];

async function loadCasas() {
  document.getElementById('casas-table-container').innerHTML = '<div class="skeleton-rows"></div>';
  document.getElementById('casa-detail').style.display = 'none';
  document.getElementById('casas-table-container').style.display = '';

  const r = await apiFetch('/api/casas');
  if (!r.ok) { toast('Error cargando casas', 'error'); return; }
  casasData = r.data.data;
  renderCasasTable(casasData);
}

function renderCasasTable(casas) {
  const el = document.getElementById('casas-table-container');
  el.innerHTML = `
    <table>
      <thead><tr>
        <th>Casa</th>
        <th>Poder Politico</th>
        <th>Desconfianza</th>
        <th>Tropas Actuales</th>
        <th>Total Especia</th>
        <th>Estado</th>
        <th>Acciones</th>
      </tr></thead>
      <tbody>
        ${casas.map(c => `
          <tr data-id="${c.id}">
            <td style="font-family:'Cinzel',serif;font-size:.9rem;font-weight:600">${c.nombre}</td>
            <td>
              <div class="poder-display">
                <div class="poder-track"><div class="poder-fill" style="width:${c.poder_politico}%"></div></div>
                <span class="poder-num">${c.poder_politico}</span>
              </div>
            </td>
            <td>
              <div class="poder-display">
                <div class="poder-track" style="max-width:120px"><div class="poder-fill" style="width:${c.nivel_desconfianza}%;background:linear-gradient(90deg,var(--danger-soft),var(--danger))"></div></div>
                <span class="poder-num" style="color:#e05050">${c.nivel_desconfianza}</span>
              </div>
            </td>
            <td class="td-mono">${fmtNum(c.tropas_actuales)}</td>
            <td class="td-mono">${fmtNum(c.total_especia)}</td>
            <td>${c.activa ? '<span class="td-label label-activa">ACTIVA</span>' : '<span class="td-label label-muerto">INACTIVA</span>'}</td>
            <td>
              <button class="btn-action" onclick="verCasa(${c.id})">Ver detalle</button>
            </td>
          </tr>`).join('')}
      </tbody>
    </table>`;
}

async function verCasa(id) {
  document.getElementById('casas-table-container').style.display = 'none';
  const detail = document.getElementById('casa-detail');
  detail.style.display = '';
  document.getElementById('casa-detail-title').textContent = 'Cargando...';

  const r = await apiFetch(`/api/casas/${id}`);
  if (!r.ok) { toast('Error cargando casa', 'error'); return; }
  const c = r.data.data;

  document.getElementById('casa-detail-title').textContent = c.nombre;

  // Tab Info
  document.getElementById('tab-info').innerHTML = `
    <div class="info-grid">
      <div class="info-card"><div class="info-card-label">Poder Politico</div><div class="info-card-value">${c.poder_politico}</div></div>
      <div class="info-card"><div class="info-card-label">Nivel Desconfianza</div><div class="info-card-value" style="color:#e05050">${c.nivel_desconfianza}</div></div>
      <div class="info-card"><div class="info-card-label">Tropas Actuales</div><div class="info-card-value">${fmtNum(c.tropas_actuales)}</div></div>
      <div class="info-card"><div class="info-card-label">Total Especia</div><div class="info-card-value">${fmtNum(c.total_especia)}</div></div>
    </div>
    <div class="info-card" style="margin-top:.75rem">
      <div class="info-card-label">Descripcion</div>
      <div class="info-card-desc" style="margin-top:.4rem">${c.descripcion || 'Sin descripcion registrada.'}</div>
    </div>
    <div style="margin-top:1.25rem;display:flex;gap:.75rem">
      <button class="btn-danger" onclick="desactivarCasa(${c.id})">Desactivar Casa</button>
    </div>`;

  // Tab Ejercito
  const ejR = await apiFetch(`/api/casas/${id}/ejercito`);
  if (ejR.ok) {
    const hist = ejR.data.data.historial;
    document.getElementById('tab-ejercito').innerHTML = hist.length === 0
      ? '<div class="empty-state">Sin historial de ejercito registrado.</div>'
      : `<table class="historial-table">
          <thead><tr><th>Fecha</th><th>Cantidad</th><th>Nota</th></tr></thead>
          <tbody>${hist.map(h => `
            <tr>
              <td class="mono">${h.fecha}</td>
              <td class="mono">${fmtNum(h.cantidad)}</td>
              <td style="color:var(--text-secondary);font-style:italic">${h.nota || '—'}</td>
            </tr>`).join('')}
          </tbody>
        </table>`;
  }

  // Tab Produccion
  const prR = await apiFetch(`/api/casas/${id}/produccion`);
  if (prR.ok) {
    const prod = prR.data.data.produccion;
    document.getElementById('tab-produccion').innerHTML = prod.length === 0
      ? '<div class="empty-state">Sin historial de produccion registrado.</div>'
      : `<table class="historial-table">
          <thead><tr><th>Recurso</th><th>Cantidad</th><th>Fecha</th><th>Prohibido</th></tr></thead>
          <tbody>${prod.map(p => `
            <tr>
              <td style="font-family:'Cinzel',serif;font-size:.82rem">${p.recurso}</td>
              <td class="mono">${p.cantidad}</td>
              <td class="mono">${p.fecha}</td>
              <td>${p.es_prohibido ? '<span class="td-label label-secreto">PROHIBIDO</span>' : '<span class="td-label">LEGAL</span>'}</td>
            </tr>`).join('')}
          </tbody>
        </table>`;
  }

  // Tabs interaction
  document.querySelectorAll('.tab-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
      document.querySelectorAll('.tab-content').forEach(t => t.classList.remove('active'));
      btn.classList.add('active');
      document.getElementById(`tab-${btn.dataset.tab}`).classList.add('active');
    });
  });

  // Reset to first tab
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  document.querySelectorAll('.tab-content').forEach(t => t.classList.remove('active'));
  document.querySelector('.tab-btn').classList.add('active');
  document.getElementById('tab-info').classList.add('active');
}

async function desactivarCasa(id) {
  if (!confirm('Desactivar esta Casa del Sistema de Presciencia?')) return;
  const r = await apiFetch(`/api/casas/${id}`, { method: 'DELETE' });
  if (r.ok) {
    toast('Casa desactivada correctamente', 'success');
    document.getElementById('btn-back-casa').click();
    loadCasas();
  } else {
    toast('Error al desactivar casa', 'error');
  }
}

document.getElementById('btn-back-casa').addEventListener('click', () => {
  document.getElementById('casa-detail').style.display = 'none';
  document.getElementById('casas-table-container').style.display = '';
});

// Modal nueva casa
document.getElementById('btn-nueva-casa').addEventListener('click', () => {
  document.getElementById('modal-nueva-casa').style.display = 'flex';
});
['modal-close-casa', 'modal-cancel-casa'].forEach(id => {
  document.getElementById(id).addEventListener('click', () => {
    document.getElementById('modal-nueva-casa').style.display = 'none';
  });
});
document.getElementById('modal-confirm-casa').addEventListener('click', async () => {
  const nombre = document.getElementById('nueva-casa-nombre').value.trim();
  const poder  = document.getElementById('nueva-casa-poder').value;
  const desc   = document.getElementById('nueva-casa-desc').value.trim();
  if (!nombre) { toast('El nombre es obligatorio', 'error'); return; }
  const r = await apiFetch('/api/casas', {
    method: 'POST',
    body: JSON.stringify({ nombre, poder_politico: Number(poder), descripcion: desc })
  });
  if (r.ok) {
    toast(`Casa "${nombre}" registrada exitosamente`, 'success');
    document.getElementById('modal-nueva-casa').style.display = 'none';
    loadCasas();
  } else {
    toast(r.data.error || 'Error al crear casa', 'error');
  }
});

// ── PLANETAS ─────────────────────────────────────────────────────────────
async function loadPlanetas() {
  const r = await apiFetch('/api/planetas');
  if (!r.ok) { toast('Error cargando planetas', 'error'); return; }
  const grid = document.getElementById('planet-grid');
  grid.innerHTML = r.data.data.map(p => `
    <div class="planet-card">
      <div class="planet-name">${p.nombre}</div>
      <div class="planet-type">${p.tipo.toUpperCase()}</div>
      <div class="planet-info">${p.clima}</div>
      <div class="planet-pop">Poblacion: ${fmtNum(p.poblacion)}</div>
      <div class="planet-control">
        <span class="planet-control-label">CONTROL ACTUAL</span>
        <span class="planet-control-value">${p.controlado_por || 'Sin control registrado'}</span>
      </div>
    </div>`).join('');
}

// ── PERSONAJES ──────────────────────────────────────────────────────────
let personajesData = [];

async function loadPersonajes() {
  const r = await apiFetch('/api/personajes');
  if (!r.ok) { toast('Error cargando personajes', 'error'); return; }
  personajesData = r.data.data;

  // Populate filter
  const casas = [...new Set(personajesData.map(p => p.casa))].sort();
  const sel = document.getElementById('filter-casa-personaje');
  const current = sel.value;
  sel.innerHTML = '<option value="">Todas las casas</option>' +
    casas.map(c => `<option value="${c}" ${c === current ? 'selected' : ''}>${c}</option>`).join('');

  renderPersonajesTable(personajesData);
}

function renderPersonajesTable(data) {
  const el = document.getElementById('personajes-table-container');
  el.innerHTML = `
    <table>
      <thead><tr>
        <th>Nombre</th>
        <th>Casa</th>
        <th>Tipo</th>
        <th>Estado</th>
        <th>Fecha Nacimiento</th>
        <th>Accion</th>
      </tr></thead>
      <tbody>
        ${data.map(p => `
          <tr>
            <td style="font-family:'Cinzel',serif;font-size:.88rem;font-weight:600">${p.nombre}</td>
            <td style="color:var(--text-secondary)">${p.casa}</td>
            <td class="td-mono">${p.tipo_personaje}</td>
            <td>${labelEstado(p.estado)}</td>
            <td class="td-mono">${p.fecha_nacimiento || '—'}</td>
            <td>
              <button class="btn-action" onclick="irAAccion(${p.id})">Registrar accion</button>
            </td>
          </tr>`).join('')}
      </tbody>
    </table>`;
}

document.getElementById('filter-casa-personaje').addEventListener('change', aplicarFiltrosPersonajes);
document.getElementById('filter-estado-personaje').addEventListener('change', aplicarFiltrosPersonajes);

function aplicarFiltrosPersonajes() {
  const casa   = document.getElementById('filter-casa-personaje').value;
  const estado = document.getElementById('filter-estado-personaje').value;
  let data = personajesData;
  if (casa)   data = data.filter(p => p.casa === casa);
  if (estado) data = data.filter(p => p.estado === estado);
  renderPersonajesTable(data);
}

function irAAccion(personajeId) {
  navigateTo('acciones');
  setTimeout(() => {
    const sel = document.getElementById('sp-personaje-select');
    if (sel) sel.value = personajeId;
  }, 400);
}

// ── REPORTES ─────────────────────────────────────────────────────────────
async function loadReportes() {
  document.getElementById('reportes-table-container').style.display = '';
  document.getElementById('reporte-detail').style.display = 'none';

  const r = await apiFetch('/api/reportes');
  if (!r.ok) { toast('Error cargando reportes', 'error'); return; }
  const el = document.getElementById('reportes-table-container');
  el.innerHTML = `
    <table>
      <thead><tr>
        <th>ID</th>
        <th>Descripcion</th>
        <th>Casa Objetivo</th>
        <th>Reportado Por</th>
        <th>Confianza</th>
        <th>Clasificacion</th>
        <th>MongoDB</th>
        <th>Ver</th>
      </tr></thead>
      <tbody>
        ${r.data.data.map(rep => `
          <tr>
            <td class="td-mono">#${rep.id}</td>
            <td style="max-width:300px;font-size:.84rem;color:var(--text-secondary);font-style:italic">${rep.descripcion.substring(0, 80)}${rep.descripcion.length > 80 ? '...' : ''}</td>
            <td style="font-family:'Cinzel',serif;font-size:.82rem">${rep.casa_objetivo}</td>
            <td style="color:var(--text-secondary)">${rep.reportado_por}</td>
            <td>${riskDots(rep.nivel_confianza)}</td>
            <td>${labelClasif(rep.clasificacion)}</td>
            <td>${rep.tiene_detalle_mongo ? '<span class="mongo-badge">MONGO</span>' : '<span style="color:var(--text-dim);font-size:.65rem;font-family:\'Share Tech Mono\',monospace">SOLO PG</span>'}</td>
            <td><button class="btn-action" onclick="verReporte(${rep.id})">Ver</button></td>
          </tr>`).join('')}
      </tbody>
    </table>`;
}

async function verReporte(id) {
  document.getElementById('reportes-table-container').style.display = 'none';
  const det = document.getElementById('reporte-detail');
  det.style.display = '';
  document.getElementById('reporte-detail-body').innerHTML = '<div class="skeleton-rows"></div>';

  const r = await apiFetch(`/api/reportes/${id}`);
  if (!r.ok) { toast('Error cargando reporte', 'error'); return; }
  const d = r.data.data;
  const pg = d.fuente_postgresql;
  const mg = d.fuente_mongodb;

  document.getElementById('reporte-detail-body').innerHTML = `
    <div class="info-grid">
      <div class="info-card">
        <div class="info-card-label">Casa Objetivo</div>
        <div class="info-card-value" style="font-size:1.1rem">${pg.casa_objetivo}</div>
      </div>
      <div class="info-card">
        <div class="info-card-label">Nivel de Confianza</div>
        <div class="info-card-value">${pg.nivel_confianza}/10</div>
      </div>
      <div class="info-card">
        <div class="info-card-label">Clasificacion</div>
        <div style="margin-top:.4rem">${labelClasif(pg.clasificacion)}</div>
      </div>
      <div class="info-card">
        <div class="info-card-label">Reportado Por</div>
        <div class="info-card-value" style="font-size:.9rem">${pg.reportado_por}</div>
      </div>
    </div>
    <div class="panel" style="margin-top:1rem">
      <div class="panel-header">
        <span class="panel-title">Descripcion — PostgreSQL</span>
        <span class="panel-badge">FUENTE PRIMARIA</span>
      </div>
      <div class="panel-body">
        <p style="font-size:.95rem;color:var(--text-primary);line-height:1.7">${pg.descripcion}</p>
      </div>
    </div>
    ${mg ? `
    <div class="panel" style="margin-top:1rem">
      <div class="panel-header">
        <span class="panel-title">Detalle Extendido — MongoDB</span>
        <span class="panel-badge" style="border-color:rgba(45,155,90,.4);color:#4db87a">MONGO</span>
      </div>
      <div class="panel-body">
        ${mg.fuentes ? `
          <div style="margin-bottom:1rem">
            <div class="info-card-label">Fuentes</div>
            <div class="reporte-fuentes">${mg.fuentes.map(f => `<span class="fuente-tag">${f}</span>`).join('')}</div>
          </div>` : ''}
        ${mg.etiquetas ? `
          <div style="margin-bottom:1rem">
            <div class="info-card-label">Etiquetas</div>
            <div class="reporte-fuentes">${mg.etiquetas.map(e => `<span class="fuente-tag" style="color:var(--spice-gold);border-color:var(--border-mid)">${e}</span>`).join('')}</div>
          </div>` : ''}
        ${mg.evidencias ? `
          <div>
            <div class="info-card-label" style="margin-bottom:.5rem">Evidencias</div>
            ${mg.evidencias.map(ev => `<div style="padding:.5rem .75rem;border-left:2px solid var(--border-mid);margin-bottom:.4rem;font-size:.85rem;color:var(--text-secondary)">${ev}</div>`).join('')}
          </div>` : ''}
      </div>
    </div>` : ''}`;
}

document.getElementById('btn-back-reporte').addEventListener('click', () => {
  document.getElementById('reporte-detail').style.display = 'none';
  document.getElementById('reportes-table-container').style.display = '';
});

// ── PREDICCIONES ─────────────────────────────────────────────────────────
let prediccionEvalId = null;

async function loadPredicciones() {
  // Resumen
  const res = await apiFetch('/api/predicciones/resumen');
  if (res.ok) {
    const stats = res.data.data.estadisticas_generales;
    document.getElementById('predicciones-resumen').innerHTML = `
      <div class="stat-card"><div class="stat-label">Total</div><div class="stat-value" style="font-size:1.5rem">${stats.total}</div></div>
      <div class="stat-card"><div class="stat-label">Cumplidas</div><div class="stat-value" style="font-size:1.5rem;color:#4db87a">${stats.cumplidas}</div></div>
      <div class="stat-card alert"><div class="stat-label">Pendientes</div><div class="stat-value" style="font-size:1.5rem">${stats.pendientes}</div></div>
      <div class="stat-card"><div class="stat-label">Riesgo Promedio</div><div class="stat-value" style="font-size:1.5rem">${stats.riesgo_promedio}</div></div>
      <div class="stat-card"><div class="stat-label">Precision Promedio</div><div class="stat-value" style="font-size:1.5rem">${stats.precision_promedio ?? '—'}%</div></div>`;
  }

  fetchPrediccionesList();
}

async function fetchPrediccionesList() {
  const cumplida  = document.getElementById('filter-pred-cumplida').value;
  const minRiesgo = document.getElementById('filter-pred-riesgo').value;

  let url = '/api/predicciones?';
  if (cumplida)  url += `cumplida=${cumplida}&`;
  if (minRiesgo) url += `min_riesgo=${minRiesgo}&`;

  const r = await apiFetch(url);
  if (!r.ok) { toast('Error cargando predicciones', 'error'); return; }

  const el = document.getElementById('predicciones-table-container');
  el.innerHTML = `
    <table>
      <thead><tr>
        <th>ID</th>
        <th>Tipo</th>
        <th>Casa</th>
        <th>Riesgo</th>
        <th>Estado</th>
        <th>Precision</th>
        <th>Fecha</th>
        <th>Accion</th>
      </tr></thead>
      <tbody>
        ${r.data.data.map(p => `
          <tr>
            <td class="td-mono">#${p.id}</td>
            <td style="font-family:'Cinzel',serif;font-size:.82rem">${p.tipo}</td>
            <td style="color:var(--text-secondary)">${p.casa}</td>
            <td>${riskDots(p.riesgo)}</td>
            <td>${p.cumplida ? '<span class="td-label label-vivo">CUMPLIDA</span>' : '<span class="td-label label-reservado">PENDIENTE</span>'}</td>
            <td>
              ${p.precision_evaluada != null ? `
                <div class="precision-bar">
                  <div class="precision-track"><div class="precision-fill" style="width:${p.precision_evaluada}%"></div></div>
                  <span class="precision-val">${p.precision_evaluada}%</span>
                </div>` : '<span style="color:var(--text-dim);font-family:\'Share Tech Mono\',monospace;font-size:.62rem">NO EVALUADA</span>'}
            </td>
            <td class="td-mono">${p.fecha}</td>
            <td>
              ${!p.cumplida ? `<button class="btn-action" onclick="abrirEvaluar(${p.id},'${p.tipo}','${p.casa}')">Evaluar</button>` : '<span style="color:var(--text-dim);font-size:.7rem">—</span>'}
            </td>
          </tr>`).join('')}
      </tbody>
    </table>`;
}

document.getElementById('btn-apply-pred-filter').addEventListener('click', fetchPrediccionesList);

function abrirEvaluar(id, tipo, casa) {
  prediccionEvalId = id;
  document.getElementById('eval-pred-info').textContent = `Prediccion #${id} — ${tipo} para ${casa}`;
  document.getElementById('eval-evento-id').value = '';
  document.getElementById('eval-result').style.display = 'none';
  document.getElementById('modal-evaluar').style.display = 'flex';
}

document.getElementById('modal-close-evaluar').addEventListener('click', () => {
  document.getElementById('modal-evaluar').style.display = 'none';
});

document.getElementById('btn-confirmar-evaluar').addEventListener('click', async () => {
  const eventoId = document.getElementById('eval-evento-id').value;
  if (!eventoId) { toast('Ingresa un ID de evento', 'error'); return; }

  const r = await apiFetch(`/api/predicciones/${prediccionEvalId}/evaluar`, {
    method: 'POST',
    body: JSON.stringify({ evento_id: Number(eventoId) })
  });

  const resultEl = document.getElementById('eval-result');
  resultEl.style.display = '';

  if (r.ok) {
    const precision = r.data.data.precision_calculada;
    resultEl.innerHTML = `
      <div style="color:#4db87a;font-family:'Cinzel',serif;font-size:.9rem;margin-bottom:.5rem">Precision calculada: ${precision}%</div>
      <div style="color:var(--text-secondary);font-size:.82rem">fn_calcular_precision() ejecutada exitosamente. La prediccion fue marcada como cumplida.</div>`;
    toast(`Precision calculada: ${precision}%`, 'success');
    fetchPrediccionesList();
  } else {
    resultEl.innerHTML = `<div style="color:#e05050;font-family:'Crimson Pro',serif;font-size:.9rem">${r.data.error || 'Error en la evaluacion'}</div>`;
    toast('Error evaluando prediccion', 'error');
  }
});

// ── ACCIONES ─────────────────────────────────────────────────────────────
async function loadAcciones() {
  const r = await apiFetch('/api/personajes');
  if (!r.ok) return;
  const sel = document.getElementById('sp-personaje-select');
  const current = sel.value;
  sel.innerHTML = '<option value="">Seleccionar personaje...</option>' +
    r.data.data.map(p => `<option value="${p.id}" ${String(p.id) === current ? 'selected' : ''}>[${p.tipo_personaje}] ${p.nombre} — ${p.casa}</option>`).join('');
}

document.getElementById('btn-ejecutar-accion').addEventListener('click', async () => {
  const personajeId = document.getElementById('sp-personaje-select').value;
  const descripcion = document.getElementById('sp-descripcion').value.trim();
  const confianza   = document.getElementById('sp-confianza').value;

  if (!personajeId) { toast('Selecciona un personaje', 'error'); return; }
  if (!descripcion) { toast('La descripcion es obligatoria', 'error'); return; }

  const badge = document.getElementById('sp-status-badge');
  badge.textContent = 'EJECUTANDO...';
  badge.style.color = 'var(--spice-bright)';

  const r = await apiFetch(`/api/personajes/${personajeId}/accion`, {
    method: 'POST',
    body: JSON.stringify({ descripcion, nivel_confianza: Number(confianza) })
  });

  const el = document.getElementById('sp-accion-result');

  if (r.ok) {
    const d = r.data.data;
    const ef = d.efectos_aplicados;
    badge.textContent = 'EJECUTADO';
    badge.style.color = '#4db87a';
    el.innerHTML = `
      <div class="sp-result">
        <div class="sp-result-msg">${d.mensaje}</div>
        <div class="sp-effect-grid">
          <div class="sp-effect-item">
            <div class="sp-effect-label">PODER POLITICO</div>
            <div class="sp-effect-values">
              <span class="sp-val-before">${ef.poder_politico_antes}</span>
              <span class="sp-val-arrow">&#8594;</span>
              <span class="sp-val-after">${ef.poder_politico_despues}</span>
            </div>
          </div>
          <div class="sp-effect-item">
            <div class="sp-effect-label">NIVEL DESCONFIANZA</div>
            <div class="sp-effect-values">
              <span class="sp-val-before">${ef.desconfianza_antes}</span>
              <span class="sp-val-arrow">&#8594;</span>
              <span class="sp-val-after" style="color:#e05050">${ef.desconfianza_despues}</span>
            </div>
          </div>
        </div>
        ${d.reporte_generado ? `
          <div style="padding:.75rem;background:rgba(200,134,10,.06);border:1px solid var(--border-dim)">
            <div class="sp-effect-label" style="margin-bottom:.4rem">REPORTE GENERADO POR EL SP</div>
            <div style="font-size:.85rem;color:var(--text-secondary);font-style:italic">${d.reporte_generado.descripcion}</div>
          </div>` : ''}
      </div>`;
    toast('Stored procedure ejecutado exitosamente', 'success');
  } else {
    badge.textContent = 'ERROR';
    badge.style.color = '#e05050';
    el.innerHTML = `<div class="sp-result-error">${r.data.error || 'Error ejecutando el SP'}</div>`;
    toast('Error ejecutando stored procedure', 'error');
  }
});

// ── TRANSFERIR ────────────────────────────────────────────────────────────
async function loadTransferir() {
  const rPl = await apiFetch('/api/planetas');
  const rCa = await apiFetch('/api/casas');
  if (!rPl.ok || !rCa.ok) return;

  const planetas = rPl.data.data;
  const casas    = rCa.data.data;

  const plSel = document.getElementById('tr-planeta-select');
  plSel.innerHTML = '<option value="">Seleccionar planeta...</option>' +
    planetas.map(p => `<option value="${p.id}">${p.nombre} (controlado por: ${p.controlado_por || '?'})</option>`).join('');

  ['tr-origen-select', 'tr-destino-select'].forEach(id => {
    document.getElementById(id).innerHTML = '<option value="">Seleccionar casa...</option>' +
      casas.map(c => `<option value="${c.id}">${c.nombre}</option>`).join('');
  });
}

document.getElementById('btn-ejecutar-transferir').addEventListener('click', async () => {
  const planetaId  = document.getElementById('tr-planeta-select').value;
  const origenId   = document.getElementById('tr-origen-select').value;
  const destinoId  = document.getElementById('tr-destino-select').value;

  if (!planetaId || !origenId || !destinoId) { toast('Completa todos los campos', 'error'); return; }
  if (origenId === destinoId) { toast('La casa origen y destino deben ser distintas', 'error'); return; }

  const r = await apiFetch('/api/planetas/transferir', {
    method: 'POST',
    body: JSON.stringify({
      planeta_id: Number(planetaId),
      casa_origen_id: Number(origenId),
      casa_destino_id: Number(destinoId)
    })
  });

  const el = document.getElementById('tr-result');
  if (r.ok) {
    const d = r.data.data;
    el.innerHTML = `
      <div class="sp-result">
        <div class="sp-result-msg">${d.mensaje}</div>
        <div style="margin:.75rem 0">
          <div class="sp-effect-label" style="margin-bottom:.5rem">OPERACIONES EJECUTADAS (ACID)</div>
          ${d.transaccion_acid.operaciones_ejecutadas.map(op => `
            <div style="display:flex;align-items:center;gap:.5rem;padding:.3rem 0;border-bottom:1px solid var(--border-dim)">
              <span style="color:var(--spice-gold);font-size:.7rem">&#10003;</span>
              <span style="font-family:'Share Tech Mono',monospace;font-size:.65rem;color:var(--text-secondary)">${op}</span>
            </div>`).join('')}
        </div>
        <div class="sp-effect-grid">
          <div class="sp-effect-item">
            <div class="sp-effect-label">${d.efectos.casa_origen.nombre} (CEDE)</div>
            <div class="sp-effect-values">
              <span class="sp-val-before">${d.efectos.casa_origen.poder_politico_antes}</span>
              <span class="sp-val-arrow">&#8594;</span>
              <span class="sp-val-after" style="color:#e05050">${d.efectos.casa_origen.poder_politico_ahora}</span>
            </div>
          </div>
          <div class="sp-effect-item">
            <div class="sp-effect-label">${d.efectos.casa_destino.nombre} (RECIBE)</div>
            <div class="sp-effect-values">
              <span class="sp-val-before">${d.efectos.casa_destino.poder_politico_antes}</span>
              <span class="sp-val-arrow">&#8594;</span>
              <span class="sp-val-after">${d.efectos.casa_destino.poder_politico_ahora}</span>
            </div>
          </div>
        </div>
      </div>`;
    toast('Transferencia ACID completada', 'success');
    loadTransferir(); // refresh selects
  } else {
    el.innerHTML = `<div class="sp-result-error">${r.data.error || 'Error en la transferencia'}</div>`;
    toast('Error en la transferencia', 'error');
  }
});

// ── EJERCITO / PRODUCCION ─────────────────────────────────────────────────
async function loadEjercito() {
  const r = await apiFetch('/api/casas');
  if (!r.ok) return;
  const casas = r.data.data;

  ['ej-casa-select', 'prod-casa-select'].forEach(id => {
    document.getElementById(id).innerHTML = '<option value="">Seleccionar casa...</option>' +
      casas.map(c => `<option value="${c.id}">${c.nombre}</option>`).join('');
  });

  // Recursos
  const rRec = await apiFetch('/api/casas/1/produccion'); // trick: we build the list from the DML we know
  // Instead, fetch once and parse
  const recursoSel = document.getElementById('prod-recurso-select');
  recursoSel.innerHTML = `
    <option value="">Seleccionar recurso...</option>
    <option value="1">1 — Especia Melange</option>
    <option value="2">2 — Agua</option>
    <option value="3">3 — Escudos Holtzman</option>
    <option value="4">4 — Atomicas (Prohibidas)</option>
    <option value="5">5 — Ornithopteros</option>
    <option value="6">6 — Cuchillos Crys</option>`;
}

document.getElementById('btn-agregar-ejercito').addEventListener('click', async () => {
  const casaId   = document.getElementById('ej-casa-select').value;
  const cantidad = document.getElementById('ej-cantidad').value;
  const nota     = document.getElementById('ej-nota').value.trim();

  if (!casaId || !cantidad) { toast('Completa los campos requeridos', 'error'); return; }

  const r = await apiFetch(`/api/casas/${casaId}/ejercito`, {
    method: 'POST',
    body: JSON.stringify({ cantidad: Number(cantidad), nota })
  });

  const el = document.getElementById('ej-result');
  if (r.ok) {
    const d = r.data.data;
    el.innerHTML = `
      <div class="sp-result-msg">Snapshot registrado. Desconfianza actual: ${d.nivel_desconfianza_actual}</div>
      <div style="margin-top:.75rem;font-family:'Share Tech Mono',monospace;font-size:.62rem;color:var(--text-dim)">El trigger trg_militarizacion fue evaluado. Si el aumento supero el 20%, la desconfianza subio automaticamente.</div>`;
    toast('Snapshot de ejercito registrado', 'success');
  } else {
    el.innerHTML = `<div class="sp-result-error">${r.data.error || 'Error'}</div>`;
    toast('Error registrando ejercito', 'error');
  }
});

document.getElementById('btn-agregar-produccion').addEventListener('click', async () => {
  const casaId    = document.getElementById('prod-casa-select').value;
  const recursoId = document.getElementById('prod-recurso-select').value;
  const cantidad  = document.getElementById('prod-cantidad').value;

  if (!casaId || !recursoId || !cantidad) { toast('Completa todos los campos', 'error'); return; }

  const r = await apiFetch(`/api/casas/${casaId}/produccion`, {
    method: 'POST',
    body: JSON.stringify({ recurso_id: Number(recursoId), cantidad: Number(cantidad) })
  });

  const el = document.getElementById('prod-result');
  if (r.ok) {
    const d = r.data.data;
    let html = `<div class="sp-result-msg">${d.mensaje}</div>`;
    if (d.alerta) {
      html += `<div style="margin-top:.75rem;padding:.75rem;background:rgba(192,57,43,.12);border:1px solid rgba(192,57,43,.3);border-left:3px solid var(--danger);font-family:'Cinzel',serif;font-size:.82rem;color:#e05050">${d.alerta}</div>`;
    }
    el.innerHTML = html;
    toast(d.alerta ? 'Alerta: umbral de especia superado' : 'Produccion registrada', d.alerta ? 'error' : 'success');
  } else {
    el.innerHTML = `<div class="sp-result-error">${r.data.error || 'Error'}</div>`;
    toast('Error registrando produccion', 'error');
  }
});

// ── INIT ────────────────────────────────────────────────────────────────
loadSection('dashboard');
