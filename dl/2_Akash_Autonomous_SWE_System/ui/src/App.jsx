import React, { useState, useEffect } from 'react';

const PRESETS = [
  {
    label: 'Rate Limiter',
    prompt: 'Build a high-performance sliding window API Rate Limiter in Python with auto cleanup',
  },
  {
    label: 'LRU Cache',
    prompt: 'Design and implement a thread-safe O(1) LRU Cache with mutex locking',
  },
  {
    label: 'JWT Auth',
    prompt: 'Create a stateless HMAC-SHA256 JWT Auth token validator with expiry checks',
  },
  {
    label: 'Circuit Breaker',
    prompt: 'Build a fault-tolerant microservice circuit breaker with failure threshold and recovery',
  },
  {
    label: 'Kadane Subarray',
    prompt: 'Implement Kadanes algorithm for maximum contiguous subarray sum with validation',
  },
  {
    label: 'Retry & DLQ',
    prompt: 'Build an exponential backoff retry executor with dead-letter queue fallback',
  },
];

const DEFAULT_CPG_CODE = `def calculate_total(items):
    unused_var = 42
    total = 0
    for item in items:
        if item > 0:
            total += item
    return total`;

const DEFAULT_ASSERTIONS = `assert calculate_total([10, -2, 5]) == 15
assert calculate_total([]) == 0
print("ALL_ASSERTIONS_PASSED")`;

export default function App() {
  const [activeTab, setActiveTab] = useState('generate');
  const [prompt, setPrompt] = useState(PRESETS[0].prompt);
  const [loading, setLoading] = useState(false);
  const [latencyMs, setLatencyMs] = useState(null);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [copied, setCopied] = useState(false);

  // v2 CPG & Sandbox state
  const [cpgCode, setCpgCode] = useState(DEFAULT_CPG_CODE);
  const [assertions, setAssertions] = useState(DEFAULT_ASSERTIONS);
  const [cpgLoading, setCpgLoading] = useState(false);
  const [cpgResult, setCpgResult] = useState(null);
  const [cpgError, setCpgError] = useState('');

  const runGenerate = async (targetPrompt = prompt) => {
    setLoading(true);
    setError('');
    const t0 = performance.now();
    try {
      const res = await fetch('/api/swe/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt: targetPrompt }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      setLatencyMs(Math.round(performance.now() - t0));
      setResult(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const runCpgAndSandbox = async () => {
    setCpgLoading(true);
    setCpgError('');
    try {
      const assertionList = assertions
        .split('\n')
        .map((s) => s.trim())
        .filter(Boolean);
      const res = await fetch('/api/v2/swe/speculative-verify', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          code: cpgCode,
          assertions: assertionList.length ? assertionList : null,
          task_description: 'Verify Python snippet in sandbox',
        }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      setCpgResult(data);
    } catch (err) {
      setCpgError(err.message);
    } finally {
      setCpgLoading(false);
    }
  };

  useEffect(() => {
    runGenerate(PRESETS[0].prompt);
  }, []);

  const handleCopy = () => {
    const code = result?.code_data?.code || '';
    if (!code) return;
    navigator.clipboard.writeText(code);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  const metrics = result?.code_data?.metrics;
  const audit = result?.defect_audit;
  const ml = audit?.ml_assessment;
  const dl = audit?.dl_assessment;
  const tests = result?.test_results;
  const spec = result?.specification;

  const mlProbPct = ml ? (ml.defect_probability * 100).toFixed(1) : '—';
  const dlProbPct = dl ? (dl.defect_probability * 100).toFixed(1) : '—';
  const testPassed = tests?.test_suite_status === 'PASS';

  return (
    <div>
      <header className="topbar">
        <div className="topbar-left">
          <div className="brand">
            <span className="brand-name">Autonomous SWE</span>
            <span className="brand-meta">v2.0 · Akash Choudhary (12301625)</span>
          </div>
          <nav className="tabs">
            <button
              className={`tab ${activeTab === 'generate' ? 'active' : ''}`}
              onClick={() => setActiveTab('generate')}
            >
              Generate &amp; Audit
            </button>
            <button
              className={`tab ${activeTab === 'cpg' ? 'active' : ''}`}
              onClick={() => setActiveTab('cpg')}
            >
              CPG &amp; Sandbox
            </button>
          </nav>
        </div>

        <div className="topbar-right">
          {latencyMs !== null && <span className="mono-text">{latencyMs} ms</span>}
          <span className="status-pill">
            <span className="status-dot" />
            Online
          </span>
          <a className="docs-link" href="/docs" target="_blank" rel="noreferrer">
            API Docs
          </a>
        </div>
      </header>

      <main className="container">
        {activeTab === 'generate' && (
          <>
            <div className="metrics-strip">
              <div className="metric-box">
                <div className="metric-label">Maintainability Index</div>
                <div className="metric-value">
                  {metrics ? `${metrics.maintainability_index} / 100` : '—'}
                </div>
                <div className="metric-sub">
                  {metrics ? `CC ${metrics.cyclomatic_complexity} · ${metrics.loc} LOC` : 'SEI Standard'}
                </div>
              </div>

              <div className="metric-box">
                <div className="metric-label">ML Defect Risk (RF)</div>
                <div className="metric-value">{ml ? `${mlProbPct}%` : '—'}</div>
                <div className="metric-sub">
                  {ml?.test_accuracy ? `Acc ${(ml.test_accuracy * 100).toFixed(1)}% · ` : ''}
                  {ml?.risk_label?.split(' ')[0] || 'Random Forest'}
                </div>
              </div>

              <div className="metric-box">
                <div className="metric-label">DL Defect Risk (PyTorch)</div>
                <div className="metric-value">{dl ? `${dlProbPct}%` : '—'}</div>
                <div className="metric-sub">
                  {dl?.test_accuracy ? `Acc ${(dl.test_accuracy * 100).toFixed(1)}% · ` : ''}
                  {dl?.risk_label?.split(' ')[0] || 'PyTorch MLP'}
                </div>
              </div>

              <div className="metric-box">
                <div className="metric-label">Sandbox Tests</div>
                <div className="metric-value">
                  {tests ? `${tests.tests_passed}/${tests.tests_executed} ${tests.test_suite_status}` : '—'}
                </div>
                <div className="metric-sub">
                  {tests?.execution_duration_ms
                    ? `${tests.execution_duration_ms} ms · Subprocess`
                    : 'Isolated subprocess'}
                </div>
              </div>
            </div>

            <div className="workspace">
              <div className="stack">
                <div className="panel">
                  <div className="panel-header">
                    <span>Specification</span>
                  </div>
                  <div className="panel-body">
                    <label className="field-label" htmlFor="prompt-input">
                      Requirement prompt
                    </label>
                    <textarea
                      id="prompt-input"
                      className="textarea"
                      value={prompt}
                      onChange={(e) => setPrompt(e.target.value)}
                    />

                    <div className="presets">
                      {PRESETS.map((p) => (
                        <button
                          key={p.label}
                          className={`preset-btn ${prompt === p.prompt ? 'selected' : ''}`}
                          onClick={() => {
                            setPrompt(p.prompt);
                            runGenerate(p.prompt);
                          }}
                        >
                          {p.label}
                        </button>
                      ))}
                    </div>

                    <button
                      className="primary-btn"
                      disabled={loading}
                      onClick={() => runGenerate(prompt)}
                    >
                      {loading ? 'Running...' : 'Run Pipeline'}
                    </button>
                    {error && (
                      <p style={{ marginTop: 10, fontSize: 12, color: 'var(--err-text)' }}>
                        Error: {error}
                      </p>
                    )}
                  </div>
                </div>

                {spec && (
                  <div className="panel">
                    <div className="panel-header">
                      <span>Vector RAG &amp; Audit</span>
                      <span className={`badge ${testPassed ? 'badge-ok' : 'badge-warn'}`}>
                        {tests?.test_suite_status}
                      </span>
                    </div>
                    <div className="panel-body">
                      <div className="kv-list">
                        <div className="kv-row">
                          <span className="kv-key">Retriever</span>
                          <span className="kv-val mono-text">{spec.rag_backend}</span>
                        </div>
                        <div className="kv-row">
                          <span className="kv-key">Top Match</span>
                          <span className="kv-val">
                            {spec.recommended_pattern}
                            {spec.rag_matches?.[0] ? ` (${spec.rag_matches[0].score})` : ''}
                          </span>
                        </div>
                        <div className="kv-row">
                          <span className="kv-key">Runner-Up</span>
                          <span className="kv-val">
                            {spec.rag_matches?.[1]
                              ? `${spec.rag_matches[1].title} (${spec.rag_matches[1].score})`
                              : '—'}
                          </span>
                        </div>
                        <div className="kv-row">
                          <span className="kv-key">Halstead / Depth</span>
                          <span className="kv-val mono-text">
                            {metrics?.halstead_volume} / {metrics?.ast_depth}
                          </span>
                        </div>
                        <div className="kv-row">
                          <span className="kv-key">Security Policy</span>
                          <span className="kv-val">{spec.security_policy}</span>
                        </div>
                      </div>
                    </div>
                  </div>
                )}
              </div>

              <div className="panel">
                <div className="panel-header">
                  <span className="mono-text">{result?.code_data?.module_name || 'output.py'}</span>
                  <button className="secondary-btn" onClick={handleCopy}>
                    {copied ? 'Copied' : 'Copy'}
                  </button>
                </div>
                <pre className="code-block">
                  {result?.code_data?.code || 'Waiting for output...'}
                </pre>
              </div>
            </div>
          </>
        )}

        {activeTab === 'cpg' && (
          <div className="workspace">
            <div className="panel">
              <div className="panel-header">
                <span>CPG &amp; Speculative Sandbox</span>
              </div>
              <div className="panel-body">
                <label className="field-label" htmlFor="cpg-code">
                  Python source
                </label>
                <textarea
                  id="cpg-code"
                  className="textarea mono"
                  style={{ minHeight: 180 }}
                  value={cpgCode}
                  onChange={(e) => setCpgCode(e.target.value)}
                />

                <label className="field-label" htmlFor="cpg-assert" style={{ marginTop: 12 }}>
                  Test assertions (one per line)
                </label>
                <textarea
                  id="cpg-assert"
                  className="textarea mono"
                  style={{ minHeight: 84, marginBottom: 14 }}
                  value={assertions}
                  onChange={(e) => setAssertions(e.target.value)}
                />

                <button
                  className="primary-btn"
                  disabled={cpgLoading}
                  onClick={runCpgAndSandbox}
                >
                  {cpgLoading ? 'Verifying...' : 'Analyze & Verify'}
                </button>
                {cpgError && (
                  <p style={{ marginTop: 10, fontSize: 12, color: 'var(--err-text)' }}>
                    Error: {cpgError}
                  </p>
                )}
              </div>
            </div>

            <div className="stack">
              {!cpgResult ? (
                <div className="panel">
                  <div className="panel-body" style={{ color: 'var(--text-muted)' }}>
                    Run <strong>Analyze &amp; Verify</strong> to inspect Code Property Graph metrics,
                    code smells, and isolated subprocess execution results.
                  </div>
                </div>
              ) : (
                <>
                  <div className="panel">
                    <div className="panel-header">
                      <span>Code Property Graph</span>
                      <span className="mono-text" style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                        {cpgResult.cpg_metrics?.semantic_graph_signature}
                      </span>
                    </div>
                    <div className="panel-body">
                      <div className="kv-list">
                        <div className="kv-row">
                          <span className="kv-key">AST Nodes</span>
                          <span className="kv-val mono-text">
                            {cpgResult.cpg_metrics?.cpg_metrics?.ast_node_count}
                          </span>
                        </div>
                        <div className="kv-row">
                          <span className="kv-key">CFG Decision Branches</span>
                          <span className="kv-val mono-text">
                            {cpgResult.cpg_metrics?.cpg_metrics?.cfg_decision_branches}
                          </span>
                        </div>
                        <div className="kv-row">
                          <span className="kv-key">Cyclomatic Complexity</span>
                          <span className="kv-val mono-text">
                            {cpgResult.cpg_metrics?.cpg_metrics?.cyclomatic_complexity}
                          </span>
                        </div>
                        <div className="kv-row">
                          <span className="kv-key">Tracked Variables</span>
                          <span className="kv-val mono-text">
                            {cpgResult.cpg_metrics?.cpg_metrics?.data_dependency_variables_tracked}
                          </span>
                        </div>
                        <div className="kv-row">
                          <span className="kv-key">Code Smells</span>
                          <span className="kv-val">
                            {cpgResult.cpg_metrics?.detected_code_smells?.length
                              ? cpgResult.cpg_metrics.detected_code_smells
                                  .map((s) => `${s.type} (${s.severity})`)
                                  .join(', ')
                              : 'None'}
                          </span>
                        </div>
                      </div>
                    </div>
                  </div>

                  <div className="panel">
                    <div className="panel-header">
                      <span>Sandbox Execution</span>
                      <span
                        className={`badge ${
                          cpgResult.speculative_sandbox?.sandbox_passed ? 'badge-ok' : 'badge-err'
                        }`}
                      >
                        {cpgResult.speculative_sandbox?.sandbox_passed ? 'PASS' : 'FAIL'}
                      </span>
                    </div>
                    <div className="panel-body">
                      <div className="kv-list">
                        <div className="kv-row">
                          <span className="kv-key">Duration</span>
                          <span className="kv-val mono-text">
                            {cpgResult.speculative_sandbox?.execution_duration_ms} ms
                          </span>
                        </div>
                        <div className="kv-row">
                          <span className="kv-key">Exit Code</span>
                          <span className="kv-val mono-text">
                            {cpgResult.speculative_sandbox?.exit_code}
                          </span>
                        </div>
                        {cpgResult.speculative_sandbox?.stdout && (
                          <div className="kv-row">
                            <span className="kv-key">Stdout</span>
                            <span className="kv-val mono-text">
                              {cpgResult.speculative_sandbox.stdout}
                            </span>
                          </div>
                        )}
                        {cpgResult.speculative_sandbox?.stderr && (
                          <div className="kv-row">
                            <span className="kv-key">Stderr</span>
                            <span className="kv-val mono-text" style={{ color: 'var(--err-text)' }}>
                              {cpgResult.speculative_sandbox.stderr}
                            </span>
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                </>
              )}
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
