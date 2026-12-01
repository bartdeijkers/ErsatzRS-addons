// Print the staging directory of a subtitle request, so the POSIX entrypoint
// can grant Deno file access to that one directory only. Runs without any
// Deno permission.
import process from "node:process";

let input = "";
process.stdin.setEncoding("utf8");
for await (const chunk of process.stdin) {
  input += chunk;
  if (input.length > 1024 * 1024) process.exit(64);
}
try {
  const staging = JSON.parse(input).staging_directory;
  // Deno's permission lists are comma separated.
  if (typeof staging !== "string" || staging === "" || /[,\0\r\n]/.test(staging)) process.exit(64);
  process.stdout.write(staging);
} catch {
  process.exit(64);
}
