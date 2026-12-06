// Keep connection failures actionable and distinguish an old API from a dead one.
export async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(path, {
      ...options,
      signal: options.signal || AbortSignal.timeout(30000),
    });
  } catch (error) {
    if (error.name === 'AbortError') throw error;
    throw new Error('Cannot reach the backend. Start ./run_aiops.sh from the project folder, then open http://127.0.0.1:5001.');
  }
  if (response.status === 404) {
    throw new Error(`The running server does not provide ${path.split('?')[0]}. Stop the old backend with Ctrl+C, run ./run_aiops.sh again, then open http://127.0.0.1:5001 and refresh.`);
  }
  const contentType = response.headers.get('content-type') || '';
  if (!contentType.includes('application/json')) {
    throw new Error('This address is serving the webpage without the expected API. Open http://127.0.0.1:5001 after starting ./run_aiops.sh.');
  }
  const data = await response.json();
  if (!response.ok) {
    throw new Error(typeof data.detail === 'string' ? data.detail : `Request rejected (${response.status}). Check your inputs and retry.`);
  }
  return data;
}

export function verifyBackend(health) {
  if (health.version !== '3.0.0') {
    throw new Error('An older backend is running. Stop it with Ctrl+C in its Terminal, run ./run_aiops.sh from this project folder, then refresh http://127.0.0.1:5001.');
  }
  return health;
}
