import { mkdirSync, renameSync, writeFileSync, utimesSync, existsSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import { defineRpcContract, type BbPluginApi } from "@get-bb/plugin-sdk";
import { z } from "zod";

export const rpcContract = defineRpcContract({
  voice_focus: {
    input: z.object({
      windowId: z.string().uuid(),
      thread: z.string().regex(/^thr_[a-zA-Z0-9_-]{1,100}$/).nullable(),
      focused: z.boolean(),
    }),
    output: z.null(),
  },
});

export default function plugin(bb: BbPluginApi) {
  const dir = join(homedir(), ".local/share/bb-deskdive");
  const file = join(dir, "focus.local");
  let owner = "";
  let previous: string | null | undefined;
  bb.rpc.register(rpcContract, {
    voice_focus: async ({ windowId, thread, focused }) => {
      // A background window may renew its own lease, never take another's.
      if (!focused && owner !== windowId) return null;
      owner = windowId;
      if (thread === previous && existsSync(file)) {
        const now = new Date();
        utimesSync(file, now, now);
      } else {
        mkdirSync(dir, { recursive: true, mode: 0o700 });
        const tmp = file + "." + windowId;
        writeFileSync(tmp, thread ?? "", { mode: 0o600 });
        renameSync(tmp, file);
        previous = thread;
      }
      return null;
    },
  });
}
