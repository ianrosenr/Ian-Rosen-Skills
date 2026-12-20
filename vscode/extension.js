// skills/shipit/ahead.py writes a request file. The window that has the terminal of shipit deletes the file and splits that terminal.
// The folder is private to the user: only a program that already runs as the user can write a request.
const fs = require("fs");
const os = require("os");
const path = require("path");
const vscode = require("vscode");

const DIR = path.join(os.homedir(), ".claude", "shipit-split");

async function look() {
  const names = fs.existsSync(DIR) ? fs.readdirSync(DIR) : [];
  for (const name of names.filter((n) => n.endsWith(".json"))) {
    const file = path.join(DIR, name);
    try {
      if (Date.now() - fs.statSync(file).mtimeMs > 10000) {
        fs.unlinkSync(file); // its program was killed, and another program can have its process id now
        continue;
      }
      const request = JSON.parse(fs.readFileSync(file, "utf8"));
      const terminals = [...vscode.window.terminals];
      const pids = await Promise.all(terminals.map((t) => t.processId));
      const parentTerminal = terminals.find((_, i) => request.pids.includes(pids[i]));
      if (!parentTerminal) continue; // another window has it
      fs.unlinkSync(file); // it fails when the request is gone: then shipit used the Terminal app
      vscode.window
        .createTerminal({ name: request.name, location: { parentTerminal }, cwd: request.cwd, shellPath: "/bin/zsh", shellArgs: ["-l", "-c", '"$0"; exec zsh -il', request.script] })
        .show(true); // true: the cursor stays where the user types
    } catch (e) {
      console.log(`shipit-split: ${e.message}`);
    }
  }
}

exports.activate = (context) => {
  fs.mkdirSync(DIR, { recursive: true, mode: 0o700 });
  const watcher = fs.watch(DIR, look);
  context.subscriptions.push({ dispose: () => watcher.close() });
};
