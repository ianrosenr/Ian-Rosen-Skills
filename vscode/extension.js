// skills/shipit/ahead.py writes a request file. The window that has the terminal of shipit deletes the file and opens a terminal.
// The folder is private to the user: only a program that already runs as the user can write a request.
const fs = require("fs");
const os = require("os");
const path = require("path");
const vscode = require("vscode");

const DIR = path.join(os.homedir(), ".claude", "shipit-terminal");

async function look() {
  for (const name of fs.readdirSync(DIR).filter((n) => n.endsWith(".json"))) {
    const file = path.join(DIR, name);
    try {
      const request = JSON.parse(fs.readFileSync(file, "utf8"));
      const pids = await Promise.all(vscode.window.terminals.map((t) => t.processId));
      if (!pids.some((p) => request.pids.includes(p))) continue; // another window has it
      fs.unlinkSync(file); // it fails when the request is gone: then shipit used the Terminal app
      vscode.window
        .createTerminal({ name: request.name, cwd: request.cwd, shellPath: "/bin/zsh", shellArgs: ["-l", "-c", '"$0"; exec zsh -il', request.script] })
        .show(true); // true: the cursor stays where the user types
    } catch (e) {
      console.log(`shipit-terminal: ${e.message}`);
    }
  }
}

exports.activate = (context) => {
  fs.mkdirSync(DIR, { recursive: true, mode: 0o700 });
  const watcher = fs.watch(DIR, look);
  context.subscriptions.push({ dispose: () => watcher.close() });
};
