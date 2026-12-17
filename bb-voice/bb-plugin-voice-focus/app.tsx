import { useEffect, useRef } from "react";
import { definePluginApp, experimental_useActiveComposer, useBbContext, useRpc } from "@get-bb/plugin-sdk/app";
import type { rpcContract } from "./server";

function VoiceFocus() {
  const rpc = useRpc<typeof rpcContract>();
  const route = useBbContext();
  const scope = experimental_useActiveComposer()?.scope;
  const thread = scope ? (scope.kind === "thread" ? scope.threadId : null) : route.threadId;
  const windowId = useRef(crypto.randomUUID());
  useEffect(() => {
    const report = () => {
      void rpc.call("voice_focus", {
        windowId: windowId.current, thread: thread ?? null, focused: document.hasFocus(),
      }).catch(() => {}); // Retry on the next heartbeat after reconnect.
    };
    report();
    window.addEventListener("focus", report);
    const timer = window.setInterval(report, 5000);
    return () => {
      window.removeEventListener("focus", report);
      window.clearInterval(timer);
    };
  }, [rpc, thread]);
  return null;
}

export default definePluginApp(app => {
  app.slots.experimental_appOverlay({ id: "voice-focus", component: VoiceFocus });
});
