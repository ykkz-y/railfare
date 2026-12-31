/* 画面とは別に動き、Pyodide(ブラウザの中の Python)で railfare を動かす */
const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/";

async function load() {
  postMessage({ stage: "計算のプログラムを読み込んでいます(最初は約6MB)" });
  const program = fetch(new URL("railfare.zip" + self.location.search, self.location)).then((response) => {
    if (!response.ok) throw new Error(response.status);
    return response.arrayBuffer();
  });
  const python = import(PYODIDE + "pyodide.mjs").then(({ loadPyodide }) => loadPyodide({ indexURL: PYODIDE }));
  const [zip, py] = await Promise.all([program, python]);
  postMessage({ stage: "計算の準備をしています" });
  py.unpackArchive(zip, "zip", { extractDir: "/app" });
  py.runPython(`
import json, sys, time
sys.path.insert(0, "/app")
from railfare import web

def answer(address):
    status, value = web.answer(address)
    return json.dumps({"status": status, "body": json.dumps(value, ensure_ascii=False)}, ensure_ascii=False)

steps = web.warm_up_steps()

def warm_up(seconds):
    """先に計算しておく分を seconds 秒だけ進める。まだ残っていれば True。"""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if next(steps, steps) is steps:
            return False
    return True
`);
  return [py.globals.get("answer"), py.globals.get("warm_up")];
}

try {
  const [answer, warmUp] = await load();
  self.onmessage = ({ data }) => {
    try {
      postMessage(JSON.parse(answer(data)));
    } catch (error) {
      console.error(error);
      postMessage({ error: "計算の途中で止まりました。" });
    }
  };
  postMessage({ ready: true });
  // 駅を選んでいる間に少しずつ進める。計算を頼まれたら、すぐ取りかかれるように短く区切る。
  const more = () => { if (warmUp(0.05)) setTimeout(more); };
  setTimeout(more, 100);
} catch (error) {
  console.error(error);
  postMessage({ error: String(error) });
}
