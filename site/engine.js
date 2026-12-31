/* 公開版で、サーバーの代わりに、このブラウザの中で計算する。画面(page.html)より先に読み込む */
window.engine = (() => {
  const here = document.currentScript.src, version = new URL(here).search;
  const file = (name) => new URL(name + version, here);
  // 変わらない答えは、先に作って置いてある。
  const READY_MADE = { "/api/stations": "stations.json", "/api/map": "map.json" };
  const PATIENCE = 120000;  // 読み込みが、この時間(ミリ秒)進まなければ、失敗とみなす
  const LOAD_ERROR = "計算のプログラムを読み込めませんでした。通信の状態を確かめてください。";
  let worker = null, ready = false, timer = 0, page = null;
  let current = null, queue = [];  // 計算中のものと、順番を待つもの

  function restart() {
    if (worker) return;
    const mine = worker = new Worker(file("worker.js"), { type: "module" });
    ready = false;
    wait();
    worker.onmessage = ({ data }) => {
      if (mine !== worker) return;
      if (data.stage) { wait(); page?.progress(data.stage); }
      else if (data.ready) { clearTimeout(timer); ready = true; page?.ready(); next(); }
      else if (data.error) stop(ready ? data.error : LOAD_ERROR);
      else {
        const { resolve } = current;
        current = null;
        resolve({ ok: data.status === 200, data: JSON.parse(data.body) });
        next();
      }
    };
    worker.onerror = () => { if (mine === worker) stop(ready ? "計算の途中で止まりました。" : LOAD_ERROR); };
  }
  function wait() {
    clearTimeout(timer);
    timer = setTimeout(() => stop(LOAD_ERROR), PATIENCE);
  }
  function stop(reason) {
    const lost = [current, ...queue].filter(Boolean), loading = !ready;
    clearTimeout(timer);
    worker.terminate();
    [worker, ready, current, queue] = [null, false, null, []];
    lost.forEach(({ reject }) => reject(new Error(reason)));
    if (loading) page?.failed(reason);
  }
  function next() {
    if (!ready || current || !queue.length) return;
    current = queue.shift();
    worker.postMessage(current.address);
  }

  async function ask(address) {
    if (address in READY_MADE) {
      const response = await fetch(file(READY_MADE[address])).catch(() => null);
      if (!response?.ok) throw new Error("駅の一覧を読み込めませんでした。通信の状態を確かめてください。");
      return { ok: true, data: await response.json() };
    }
    restart();
    return new Promise((resolve, reject) => {
      // まだ始めていない同じ種類の計算は、新しいものに取りかえる。
      const kind = address.split("?")[0];
      queue = queue.filter((job) => job.kind !== kind || job.reject(new Error("新しい計算に取りかえました。")));
      queue.push({ address, kind, resolve, reject });
      next();
    });
  }
  return { ask, restart, prepare(callbacks) { page = callbacks; restart(); } };
})();
