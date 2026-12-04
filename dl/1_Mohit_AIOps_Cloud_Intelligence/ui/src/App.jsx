import React, { useState, useEffect, useRef } from 'react';

const PAGES = [
  {
    id: 'telemetry',
    label: 'Live Telemetry & Controls',
    desc: 'Health KPIs, sliders, chaos presets & stream chart'
  },
  {
    id: 'deeplearning',
    label: 'PyTorch Deep Learning (v2.0)',
    desc: '1D-CNN Autoencoder MSE, feature attribution & eBPF'
  },
  {
    id: 'rca',
    label: 'Executive RCA & Agents',
    desc: '4-stage pipeline status & generated incident brief'
  }
];

export default function App() {
  const [activePage, setActivePage] = useState('telemetry');
  const [drawerOpen, setDrawerOpen] = useState(false);

  const [cpu, setCpu] = useState(22);
  const [mem, setMem] = useState(41);
  const [lat, setLat] = useState(18);
  const [sock, setSock] = useState(120);

  const [healthIndex, setHealthIndex] = useState(100);
  const [isAnomaly, setIsAnomaly] = useState(false);
  const [anomalyScore, setAnomalyScore] = useState(0.0367);
  const [matchedRunbook, setMatchedRunbook] = useState('None (System Healthy)');
  const [ragConfidence, setRagConfidence] = useState(100);
  const [mttr, setMttr] = useState(0);
  const [rcaReport, setRcaReport] = useState('Waiting for telemetry ingestion...');
  const [latencyMs, setLatencyMs] = useState(4);
  const [copied, setCopied] = useState(false);

  const [temporalResult, setTemporalResult] = useState(null);
  const [ebpfResult, setEbpfResult] = useState(null);
  const [slmResult, setSlmResult] = useState(null);

  const windowRef = useRef(
    Array.from({ length: 12 }, () => ({ cpu: 22, memory: 41, latency: 18, sockets: 120 }))
  );
  const historyRef = useRef({
    cpu: [20, 22, 21, 24, 22, 22],
    mem: [40, 41, 41, 42, 40, 41]
  });

  const chartRef = useRef(null);
  const chartInstance = useRef(null);

  useEffect(() => {
    if (activePage !== 'telemetry') {
      if (chartInstance.current) {
        chartInstance.current.destroy();
        chartInstance.current = null;
      }
      return;
    }

    if (window.Chart && chartRef.current) {
      if (!chartInstance.current) {
        chartInstance.current = new window.Chart(chartRef.current, {
          type: 'line',
          data: {
            labels: ['-50s', '-40s', '-30s', '-20s', '-10s', 'Now'],
            datasets: [
              {
                label: 'CPU %',
                data: [...historyRef.current.cpu],
                borderColor: '#0284c7',
                backgroundColor: 'rgba(2, 132, 199, 0.12)',
                borderWidth: 3,
                tension: 0.3,
                fill: true,
                pointRadius: 4,
                pointBackgroundColor: '#0284c7'
              },
              {
                label: 'RAM %',
                data: [...historyRef.current.mem],
                borderColor: '#4f46e5',
                backgroundColor: 'rgba(79, 70, 229, 0.12)',
                borderWidth: 3,
                tension: 0.3,
                fill: true,
                pointRadius: 4,
                pointBackgroundColor: '#4f46e5'
              }
            ]
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { labels: { color: '#334155', font: { size: 12, weight: 'bold' } } } },
            scales: {
              y: { min: 0, max: 100, ticks: { color: '#64748b' }, grid: { color: '#e2e8f0' } },
              x: { ticks: { color: '#64748b' }, grid: { display: false } }
            }
          }
        });
      } else {
        const d = chartInstance.current.data.datasets;
        d[0].data = [...historyRef.current.cpu];
        d[1].data = [...historyRef.current.mem];
        chartInstance.current.update();
      }
    }
  }, [cpu, mem, activePage]);

  const sendTelemetry = async (cVal = cpu, mVal = mem, lVal = lat, sVal = sock) => {
    const t0 = performance.now();
    const nextPoint = { cpu: cVal, memory: mVal, latency: lVal, sockets: sVal };
    windowRef.current = [...windowRef.current.slice(-11), nextPoint];
    historyRef.current = {
      cpu: [...historyRef.current.cpu.slice(1), cVal],
      mem: [...historyRef.current.mem.slice(1), mVal]
    };

    try {
      const [resV1, resV2] = await Promise.all([
        fetch('/api/aiops/telemetry', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(nextPoint)
        }),
        fetch('/api/v2/telemetry/temporal-anomaly', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ window: windowRef.current, scenario: 'auto' })
        })
      ]);
      const data = await resV1.json();
      const dataV2 = await resV2.json();
      setLatencyMs(Math.round(performance.now() - t0));

      setHealthIndex(data.monitoring.system_health_index || 95.0);
      setIsAnomaly(data.monitoring.is_anomaly);
      setAnomalyScore(data.monitoring.anomaly_score);
      setMatchedRunbook(data.investigation.retrieved_runbook.title);
      setRagConfidence(Math.round((data.investigation.rag_confidence || 0.9) * 100));
      setMttr(data.remediation.estimated_recovery_time_sec ?? 0);
      setRcaReport(data.rca_report);

      if (dataV2 && dataV2.temporal_anomaly_detection) {
        setTemporalResult(dataV2.temporal_anomaly_detection);
        setEbpfResult(dataV2.ebpf_kernel_probe);
        setSlmResult(dataV2.slm_chain_of_thought_rca);
      }
    } catch (err) {
      setRcaReport('AIOps Microservice API Error: ' + err.message);
    }
  };

  useEffect(() => {
    sendTelemetry(cpu, mem, lat, sock);
  }, []);

  const handleCopy = () => {
    navigator.clipboard.writeText(rcaReport);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const selectPage = (id) => {
    setActivePage(id);
    setDrawerOpen(false);
  };

  const currentPageMeta = PAGES.find((p) => p.id === activePage) || PAGES[0];

  return (
    <div>
      {/* Hamburger Slide-Out Drawer */}
      {drawerOpen && <div className="drawer-backdrop" onClick={() => setDrawerOpen(false)} />}
      <aside className={`drawer ${drawerOpen ? 'open' : ''}`}>
        <div className="drawer-header">
          <div>
            <div style={{ fontSize: '15px', fontWeight: 800 }}>Navigation</div>
            <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>INT422 Group Capstone</div>
          </div>
          <button className="hamburger-btn" onClick={() => setDrawerOpen(false)} aria-label="Close menu">
            ✕
          </button>
        </div>

        {PAGES.map((page) => (
          <button
            key={page.id}
            className={`nav-item ${activePage === page.id ? 'active' : ''}`}
            onClick={() => selectPage(page.id)}
          >
            <span>{page.label}</span>
            <span className="nav-item-sub">{page.desc}</span>
          </button>
        ))}

        <div style={{ marginTop: 'auto', paddingTop: '16px', borderTop: '1px solid var(--border-solid)', fontSize: '12px', color: 'var(--text-muted)', lineHeight: 1.6 }}>
          <strong style={{ color: 'var(--text-main)' }}>Team Members</strong>
          <div>Mohit Raj Deo (12323329 | 62)</div>
          <div>Akash Choudhary (12301625 | 11)</div>
          <div>Saif Siddique (12308813 | 44)</div>
        </div>
      </aside>

      {/* Header */}
      <header>
        <div style={{ display: 'flex', alignItems: 'center', gap: '14px' }}>
          <button className="hamburger-btn" onClick={() => setDrawerOpen(true)} aria-label="Open navigation menu">
            ☰
          </button>
          <div className="brand-badge">P</div>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
              <h1 style={{ fontSize: '18px', fontWeight: 800 }}>PulseWatch</h1>
              <span style={{ backgroundColor: '#e0f2fe', color: '#0369a1', fontSize: '11px', padding: '3px 9px', borderRadius: '6px', fontWeight: 800 }}>
                v2.0
              </span>
            </div>
            <p style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
              Server Telemetry &amp; Anomaly Monitor • Mohit, Akash &amp; Saif
            </p>
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <div className="chip">{currentPageMeta.label}</div>
          <div className="chip">LATENCY: {latencyMs}ms</div>
          <div className="status-chip">
            <span className="pulse-dot"></span>
            <span>ONLINE :5001</span>
          </div>
        </div>
      </header>

      {/* Main Container */}
      <main>
        <div className="page-header">
          <div>
            <h2 className="page-title">{currentPageMeta.label}</h2>
            <p className="page-subtitle">{currentPageMeta.desc}</p>
          </div>
          <button className="btn btn-solid-dark" onClick={() => setDrawerOpen(true)}>
            ☰ Switch Page
          </button>
        </div>

        {/* PAGE 1: LIVE TELEMETRY & OVERVIEW */}
        {activePage === 'telemetry' && (
          <>
            <div className="grid-4">
              <div className="stat-card">
                <div className="stat-label">System Health Index</div>
                <div className="stat-val" style={{ color: healthIndex < 50 ? 'var(--solid-red)' : (healthIndex < 75 ? 'var(--solid-amber)' : 'var(--solid-green)') }}>
                  {Math.round(healthIndex)}%
                </div>
                <div className="stat-sub">{healthIndex < 50 ? 'CRITICAL STATE' : (healthIndex < 75 ? 'DEGRADED PERFORMANCE' : 'OPTIMAL BASELINE')}</div>
              </div>

              <div className="stat-card">
                <div className="stat-label">ML Anomaly Status</div>
                <div className="stat-val" style={{ fontSize: '20px', color: isAnomaly ? 'var(--solid-red)' : 'var(--solid-green)' }}>
                  {isAnomaly ? 'ANOMALY DETECTED' : 'NORMAL'}
                </div>
                <div className="stat-sub">Isolation Forest Score: <strong>{anomalyScore}</strong></div>
              </div>

              <div className="stat-card">
                <div className="stat-label">Matched SRE Runbook</div>
                <div className="stat-val" style={{ fontSize: '15px', marginTop: '10px', color: 'var(--solid-blue)', lineHeight: 1.4 }}>
                  {matchedRunbook}
                </div>
                <div className="stat-sub">Match Confidence: <strong>{ragConfidence}%</strong></div>
              </div>

              <div className="stat-card">
                <div className="stat-label">Estimated MTTR</div>
                <div className="stat-val" style={{ color: 'var(--solid-amber)' }}>
                  {mttr}s
                </div>
                <div className="stat-sub">PyTorch MSE: <strong>{temporalResult?.reconstruction_loss_mse ?? '—'}</strong></div>
              </div>
            </div>

            <div className="grid-2">
              <div className="card">
                <div className="card-header">
                  <span className="card-title">Live Telemetry Ingestion Controls</span>
                  <span className="chip">4 FEATURES</span>
                </div>

                <div className="control-group">
                  <div className="control-label">
                    <span>CPU Utilization</span>
                    <span>{cpu}%</span>
                  </div>
                  <input type="range" min="1" max="100" value={cpu} onChange={(e) => { const v = Number(e.target.value); setCpu(v); sendTelemetry(v, mem, lat, sock); }} />
                </div>

                <div className="control-group">
                  <div className="control-label">
                    <span>Memory Consumption</span>
                    <span>{mem}%</span>
                  </div>
                  <input type="range" min="1" max="100" value={mem} onChange={(e) => { const v = Number(e.target.value); setMem(v); sendTelemetry(cpu, v, lat, sock); }} />
                </div>

                <div className="control-group">
                  <div className="control-label">
                    <span>HTTP / TCP Latency (ms)</span>
                    <span>{lat}ms</span>
                  </div>
                  <input type="range" min="5" max="2500" value={lat} onChange={(e) => { const v = Number(e.target.value); setLat(v); sendTelemetry(cpu, mem, v, sock); }} />
                </div>

                <div className="control-group">
                  <div className="control-label">
                    <span>Active Sockets</span>
                    <span>{sock}</span>
                  </div>
                  <input type="range" min="10" max="5000" value={sock} onChange={(e) => { const v = Number(e.target.value); setSock(v); sendTelemetry(cpu, mem, lat, v); }} />
                </div>

                <div className="card-header" style={{ marginTop: '20px', marginBottom: '12px' }}>
                  <span className="card-title" style={{ fontSize: '13px' }}>Chaos Fault Injection Presets</span>
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '10px' }}>
                  <button className="btn btn-solid-dark" onClick={() => { setCpu(22); setMem(41); setLat(18); setSock(120); sendTelemetry(22, 41, 18, 120); }}>
                    Normal Baseline
                  </button>
                  <button className="btn btn-solid-red" onClick={() => { setCpu(94); setMem(95); setLat(450); setSock(420); sendTelemetry(94, 95, 450, 420); }}>
                    Memory Leak (RB-104)
                  </button>
                  <button className="btn btn-solid-red" onClick={() => { setCpu(98); setMem(55); setLat(320); setSock(250); sendTelemetry(98, 55, 320, 250); }}>
                    CPU Choke (RB-108)
                  </button>
                  <button className="btn btn-solid-red" onClick={() => { setCpu(85); setMem(88); setLat(1200); setSock(3200); sendTelemetry(85, 88, 1200, 3200); }}>
                    Socket Storm (RB-212)
                  </button>
                </div>
              </div>

              <div className="card">
                <div className="card-header">
                  <span className="card-title">Live Telemetry Stream Trend</span>
                  <button className="btn" onClick={() => sendTelemetry()}>⚡ Sample Now</button>
                </div>
                <div style={{ position: 'relative', height: '340px', width: '100%' }}>
                  <canvas ref={chartRef}></canvas>
                </div>
              </div>
            </div>
          </>
        )}

        {/* PAGE 2: PYTORCH DEEP LEARNING (v2.0) */}
        {activePage === 'deeplearning' && (
          <>
            <div className="card" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '20px' }}>
              <div>
                <div className="stat-label">Deep Learning Engine</div>
                <div style={{ fontSize: '16px', fontWeight: 800, color: 'var(--solid-blue)', marginTop: '4px' }}>PyTorch 1D-CNN Autoencoder (v2.0)</div>
              </div>
              <div>
                <div className="stat-label">Classical ML Baseline</div>
                <div style={{ fontSize: '16px', fontWeight: 800, marginTop: '4px' }}>Isolation Forest (100 Trees)</div>
              </div>
              <div>
                <div className="stat-label">Temporal Window</div>
                <div style={{ fontSize: '16px', fontWeight: 800, color: 'var(--solid-green)', marginTop: '4px' }}>12 Steps × 4 Features</div>
              </div>
              <div>
                <div className="stat-label">Decision Threshold</div>
                <div style={{ fontSize: '16px', fontWeight: 800, color: 'var(--solid-purple)', marginTop: '4px' }}>MSE &gt; 0.018</div>
              </div>
            </div>

            {temporalResult && (
              <>
                <div className="grid-4">
                  <div className="stat-card">
                    <div className="stat-label">Temporal Status</div>
                    <div className="stat-val" style={{ fontSize: '19px', color: temporalResult.is_anomaly ? 'var(--solid-red)' : 'var(--solid-green)' }}>
                      {temporalResult.is_anomaly ? 'TEMPORAL ANOMALY' : 'TEMPORAL NOMINAL'}
                    </div>
                    <div className="stat-sub">{temporalResult.model_version}</div>
                  </div>

                  <div className="stat-card">
                    <div className="stat-label">Reconstruction MSE</div>
                    <div className="stat-val" style={{ color: temporalResult.is_anomaly ? 'var(--solid-red)' : 'var(--solid-green)' }}>
                      {temporalResult.reconstruction_loss_mse}
                    </div>
                    <div className="stat-sub">Threshold: {temporalResult.threshold}</div>
                  </div>

                  <div className="stat-card">
                    <div className="stat-label">DL Confidence</div>
                    <div className="stat-val" style={{ color: 'var(--solid-purple)' }}>
                      {Math.round((temporalResult.anomaly_confidence_score || 0) * 100)}%
                    </div>
                    <div className="stat-sub">Status: {slmResult?.status}</div>
                  </div>

                  <div className="stat-card">
                    <div className="stat-label">eBPF Kernel Verdict</div>
                    <div className="stat-val" style={{ fontSize: '16px', marginTop: '10px', color: 'var(--solid-blue)' }}>
                      {ebpfResult?.kernel_verdict}
                    </div>
                    <div className="stat-sub">{ebpfResult?.ebpf_probe}</div>
                  </div>
                </div>

                <div className="grid-2" style={{ gridTemplateColumns: '1fr 1fr' }}>
                  <div className="card">
                    <div className="card-header">
                      <span className="card-title">Per-Feature MSE Attribution</span>
                    </div>
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px' }}>
                      <div style={{ background: 'var(--bg-subtle)', padding: '16px', borderRadius: '10px' }}>
                        <div className="stat-label">CPU MSE</div>
                        <div style={{ fontSize: '20px', fontWeight: 800, marginTop: '6px' }}>{temporalResult.feature_loss_attribution?.cpu_mse}</div>
                      </div>
                      <div style={{ background: 'var(--bg-subtle)', padding: '16px', borderRadius: '10px' }}>
                        <div className="stat-label">Memory MSE</div>
                        <div style={{ fontSize: '20px', fontWeight: 800, marginTop: '6px' }}>{temporalResult.feature_loss_attribution?.memory_mse}</div>
                      </div>
                      <div style={{ background: 'var(--bg-subtle)', padding: '16px', borderRadius: '10px' }}>
                        <div className="stat-label">Latency MSE</div>
                        <div style={{ fontSize: '20px', fontWeight: 800, marginTop: '6px' }}>{temporalResult.feature_loss_attribution?.latency_mse}</div>
                      </div>
                      <div style={{ background: 'var(--bg-subtle)', padding: '16px', borderRadius: '10px' }}>
                        <div className="stat-label">Sockets MSE</div>
                        <div style={{ fontSize: '20px', fontWeight: 800, marginTop: '6px' }}>{temporalResult.feature_loss_attribution?.sockets_mse}</div>
                      </div>
                    </div>
                  </div>

                  <div className="card">
                    <div className="card-header">
                      <span className="card-title">Chain-of-Thought Diagnostic Reasoning</span>
                    </div>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '10px', fontSize: '14px', color: 'var(--text-sub)', lineHeight: 1.6 }}>
                      {slmResult?.chain_of_thought?.map((step, i) => (
                        <div key={i} style={{ background: 'var(--bg-subtle)', padding: '12px 14px', borderRadius: '8px' }}>
                          {step}
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </>
            )}
          </>
        )}

        {/* PAGE 3: EXECUTIVE RCA & AGENTS */}
        {activePage === 'rca' && (
          <>
            <div className="pipeline-tracker">
              <div className="pipeline-node active-node">
                <div className="pipeline-step">Stage 1: Ingestion</div>
                <div className="pipeline-title">Telemetry Streamer</div>
                <div className="pipeline-desc">Rolling buffer &amp; CPU/RAM gradients</div>
              </div>
              <div className="pipeline-node active-node">
                <div className="pipeline-step">Stage 2: Inference</div>
                <div className="pipeline-title">Dual ML/DL Engines</div>
                <div className="pipeline-desc">PyTorch Autoencoder + Isolation Forest</div>
              </div>
              <div className="pipeline-node active-node">
                <div className="pipeline-step">Stage 3: Investigation</div>
                <div className="pipeline-title">Runbook Matcher</div>
                <div className="pipeline-desc">Matches 4 SRE SOPs with nominal gating</div>
              </div>
              <div className="pipeline-node active-node">
                <div className="pipeline-step">Stage 4: Synthesis</div>
                <div className="pipeline-title">Executive RCA</div>
                <div className="pipeline-desc">Structured incident brief &amp; MTTR estimate</div>
              </div>
            </div>

            <div className="card">
              <div className="card-header">
                <span className="card-title">Incident Report Stream</span>
                <div style={{ display: 'flex', gap: '10px' }}>
                  <button className="btn btn-solid-dark" onClick={handleCopy}>
                    {copied ? '✓ Copied' : '📋 Copy RCA'}
                  </button>
                  <button className="btn" onClick={() => sendTelemetry()}>
                    ⚡ Force Cycle
                  </button>
                </div>
              </div>
              <div className="terminal-box">{rcaReport}</div>
            </div>
          </>
        )}
      </main>
    </div>
  );
}
