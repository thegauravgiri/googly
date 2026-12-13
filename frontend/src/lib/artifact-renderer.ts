import { api, resolveAssetUrl } from "./api";
import type { ChatArtifact } from "./types";

// In-memory cache of assetId -> Promise<dataUrl>
const assetDataUrlCache = new Map<string, Promise<string>>();

// Matches both relative `/api/v1/assets/{id}` and full `https://.../api/v1/assets/{id}`
const ASSET_URL_REGEX =
  /(?:https?:\/\/[^"'()\s<>]+)?\/api\/v1\/assets\/([a-zA-Z0-9_-]+)(?!\/data-url)/g;

async function blobToDataUrl(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onloadend = () => {
      if (typeof reader.result === "string") {
        resolve(reader.result);
      } else {
        reject(new Error("Failed to read blob as data URL"));
      }
    };
    reader.onerror = () => reject(new Error("FileReader error"));
    reader.readAsDataURL(blob);
  });
}

export async function getCachedAssetDataUrl(assetId: string): Promise<string> {
  const existing = assetDataUrlCache.get(assetId);
  if (existing) return existing;

  const promise = (async () => {
    try {
      const res = await api.assets.getDataUrl(assetId);
      if (res?.data_url) return res.data_url;
    } catch {
      // Fallback for unauthenticated viewers (e.g. /shared/[slug]) via capability URL
    }

    const fallbackUrl = resolveAssetUrl(`/api/v1/assets/${encodeURIComponent(assetId)}`);
    try {
      const resp = await fetch(fallbackUrl);
      if (resp.ok) {
        const blob = await resp.blob();
        return await blobToDataUrl(blob);
      }
    } catch {
      // Fallback to direct URL if fetch/CORS fails
    }
    return fallbackUrl;
  })();

  assetDataUrlCache.set(assetId, promise);

  try {
    return await promise;
  } catch (err) {
    assetDataUrlCache.delete(assetId);
    throw err;
  }
}

/**
 * Find every `/api/v1/assets/{id}` URL in htmlCode and inline it as a
 * base64 `data:image/...` URI so sandboxed opaque-origin iframes render
 * with zero CORS taint and 100% reliable PNG export.
 */
export async function inlineArtifactAssets(htmlCode: string): Promise<string> {
  if (!htmlCode) return "";

  const ids = new Set<string>();
  ASSET_URL_REGEX.lastIndex = 0;
  let match: RegExpExecArray | null;
  while ((match = ASSET_URL_REGEX.exec(htmlCode)) !== null) {
    if (match[1]) ids.add(match[1]);
  }

  if (ids.size === 0) return htmlCode;

  const resolvedMap = new Map<string, string>();
  await Promise.all(
    Array.from(ids).map(async (id) => {
      try {
        const dataUrl = await getCachedAssetDataUrl(id);
        resolvedMap.set(id, dataUrl);
      } catch {
        // Leave fallback URL if unavailable
        resolvedMap.set(id, resolveAssetUrl(`/api/v1/assets/${encodeURIComponent(id)}`));
      }
    })
  );

  ASSET_URL_REGEX.lastIndex = 0;
  return htmlCode.replace(ASSET_URL_REGEX, (fullMatch, id: string) => {
    return resolvedMap.get(id) || fullMatch;
  });
}

function addCrossOriginToGoogleFonts(html: string): string {
  return html.replace(
    /<link\b([^>]*href=["']https:\/\/fonts\.googleapis\.com[^"']*["'][^>]*)>/gi,
    (tag, attrs: string) => {
      if (/crossorigin\b/i.test(attrs)) return tag;
      return `<link crossorigin="anonymous"${attrs}>`;
    }
  );
}

/**
 * Build a self-contained HTML srcDoc for a strictly sandboxed iframe
 * (`sandbox="allow-scripts"`, NO `allow-same-origin`).
 * Loads our locally bundled `/vendor/capture.js` (modern-screenshot) and wires
 * up the `GOOGLY_CAPTURE_PNG` postMessage bridge.
 */
export function buildSandboxedArtifactSrcDoc(
  inlinedHtml: string,
  width: number,
  height: number,
  origin?: string
): string {
  const safeOrigin =
    origin ||
    (typeof window !== "undefined" ? window.location.origin : "");
  const captureScriptUrl = safeOrigin
    ? `${safeOrigin}/vendor/capture.js`
    : "/vendor/capture.js";

  const bridgeSnippet = `
<script src="${captureScriptUrl}"></script>
<script>
(function() {
  function waitForCaptureLib(timeoutMs) {
    return new Promise(function(resolve, reject) {
      if (window.modernScreenshot && typeof window.modernScreenshot.domToPng === "function") {
        resolve(window.modernScreenshot);
        return;
      }
      var start = Date.now();
      var timer = setInterval(function() {
        if (window.modernScreenshot && typeof window.modernScreenshot.domToPng === "function") {
          clearInterval(timer);
          resolve(window.modernScreenshot);
        } else if (Date.now() - start > timeoutMs) {
          clearInterval(timer);
          reject(new Error("PNG capture engine failed to initialize"));
        }
      }, 40);
    });
  }

  function waitForImages(timeoutMs) {
    var imgs = Array.prototype.slice.call(document.images || []);
    if (!imgs.length) return Promise.resolve();
    return Promise.race([
      Promise.all(imgs.map(function(img) {
        if (img.complete) {
          return typeof img.decode === "function" ? img.decode().catch(function(){}) : Promise.resolve();
        }
        return new Promise(function(res) {
          img.addEventListener("load", res, { once: true });
          img.addEventListener("error", res, { once: true });
        });
      })),
      new Promise(function(res) { setTimeout(res, timeoutMs); })
    ]);
  }

  function waitForFonts(timeoutMs) {
    if (!document.fonts || !document.fonts.ready) return Promise.resolve();
    return Promise.race([
      document.fonts.ready.catch(function(){}),
      new Promise(function(res) { setTimeout(res, timeoutMs); })
    ]);
  }

  window.addEventListener("load", function() {
    try {
      window.parent.postMessage({ type: "GOOGLY_ARTIFACT_READY" }, "*");
    } catch (e) {}
  });

  window.addEventListener("message", async function(event) {
    var data = event && event.data;
    if (!data || data.type !== "GOOGLY_CAPTURE_PNG") return;
    var reqId = data.requestId || "";
    var targetW = Number(data.width) || ${width};
    var targetH = Number(data.height) || ${height};
    var scale = Number(data.scale) || 1;
    try {
      var lib = await waitForCaptureLib(4000);
      await waitForFonts(2500);
      await waitForImages(2500);

      var body = document.body;
      var htmlEl = document.documentElement;
      var bodyBg = body ? getComputedStyle(body).backgroundColor : "";
      var htmlBg = htmlEl ? getComputedStyle(htmlEl).backgroundColor : "";
      var isTransparent = function(c) {
        return !c || c === "transparent" || c === "rgba(0, 0, 0, 0)";
      };
      var fallbackBg = isTransparent(bodyBg) && !isTransparent(htmlBg) ? htmlBg : undefined;

      var dataUrl = await lib.domToPng(body || htmlEl, {
        width: targetW,
        height: targetH,
        scale: scale,
        backgroundColor: fallbackBg,
        filter: function(node) {
          return !(node && node.nodeName === "SCRIPT");
        }
      });

      window.parent.postMessage({
        type: "GOOGLY_CAPTURE_PNG_RESULT",
        requestId: reqId,
        dataUrl: dataUrl
      }, "*");
    } catch (err) {
      window.parent.postMessage({
        type: "GOOGLY_CAPTURE_PNG_ERROR",
        requestId: reqId,
        error: err && err.message ? err.message : String(err)
      }, "*");
    }
  });
})();
</script>`;

  const baseResetStyle = `<style data-googly-base>html{margin:0;padding:0;width:${width}px;height:${height}px;overflow:hidden;}body{margin:0;width:${width}px;height:${height}px;overflow:hidden;box-sizing:border-box;}</style>`;

  const normalized = addCrossOriginToGoogleFonts(inlinedHtml.trim());

  const hasHtmlTag = /<html[\s>]/i.test(normalized);
  if (!hasHtmlTag) {
    return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=${width}, initial-scale=1" />
${baseResetStyle}
</head>
<body>
${normalized}
${bridgeSnippet}
</body>
</html>`;
  }

  let out = normalized;
  if (/<head[\s>]/i.test(out)) {
    out = out.replace(/<head([^>]*)>/i, `<head$1>\n${baseResetStyle}`);
  } else {
    out = out.replace(/<html([^>]*)>/i, `<html$1>\n<head>${baseResetStyle}</head>`);
  }

  if (/<\/body>/i.test(out)) {
    out = out.replace(/<\/body>/i, `${bridgeSnippet}\n</body>`);
  } else if (/<\/html>/i.test(out)) {
    out = out.replace(/<\/html>/i, `${bridgeSnippet}\n</html>`);
  } else {
    out = `${out}\n${bridgeSnippet}`;
  }
  return out;
}

export function slugifyFilename(title: string, fallback = "googly-artifact"): string {
  const cleaned = (title || "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 64);
  return cleaned || fallback;
}

export function triggerDownload(href: string, filename: string): void {
  const a = document.createElement("a");
  a.href = href;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
}

/**
 * Capture PNG from an already-mounted sandboxed iframe via postMessage.
 */
export function capturePngFromIframe(
  iframe: HTMLIFrameElement,
  width: number,
  height: number,
  scale = 1
): Promise<string> {
  return new Promise((resolve, reject) => {
    const win = iframe.contentWindow;
    if (!win) {
      reject(new Error("Preview frame is not ready yet."));
      return;
    }

    const requestId = `cap-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    const timeout = window.setTimeout(() => {
      window.removeEventListener("message", onMessage);
      reject(new Error("Timed out while rendering PNG export."));
    }, 20000);

    const onMessage = (event: MessageEvent) => {
      if (event.source !== win) return;
      const data = event.data as
        | { type?: string; requestId?: string; dataUrl?: string; error?: string }
        | null;
      if (!data || data.requestId !== requestId) return;

      if (data.type === "GOOGLY_CAPTURE_PNG_RESULT" && data.dataUrl) {
        window.clearTimeout(timeout);
        window.removeEventListener("message", onMessage);
        resolve(data.dataUrl);
      } else if (data.type === "GOOGLY_CAPTURE_PNG_ERROR") {
        window.clearTimeout(timeout);
        window.removeEventListener("message", onMessage);
        reject(new Error(data.error || "Failed to capture artifact PNG."));
      }
    };

    window.addEventListener("message", onMessage);
    win.postMessage(
      {
        type: "GOOGLY_CAPTURE_PNG",
        requestId,
        width,
        height,
        scale,
      },
      "*"
    );
  });
}

/**
 * Headless one-click PNG export for any artifact (even when the Split-Pane Canvas is closed).
 * Uses a temporary hidden strictly sandboxed iframe (`sandbox="allow-scripts"`).
 */
export async function exportArtifactAsPng(
  artifact: ChatArtifact,
  mountedIframe?: HTMLIFrameElement | null
): Promise<void> {
  const filename = `${slugifyFilename(artifact.title)}-v${artifact.version || 1}.png`;

  if (mountedIframe && mountedIframe.contentWindow) {
    const dataUrl = await capturePngFromIframe(
      mountedIframe,
      artifact.width,
      artifact.height,
      1
    );
    triggerDownload(dataUrl, filename);
    return;
  }

  const inlined = await inlineArtifactAssets(artifact.html_code);
  const srcDoc = buildSandboxedArtifactSrcDoc(
    inlined,
    artifact.width,
    artifact.height
  );

  const iframe = document.createElement("iframe");
  iframe.setAttribute("sandbox", "allow-scripts");
  iframe.style.position = "fixed";
  iframe.style.left = "-99999px";
  iframe.style.top = "0";
  iframe.style.width = `${artifact.width}px`;
  iframe.style.height = `${artifact.height}px`;
  iframe.style.border = "0";
  iframe.style.opacity = "0";
  iframe.style.pointerEvents = "none";

  try {
    await new Promise<void>((resolve) => {
      let settled = false;
      const done = () => {
        if (settled) return;
        settled = true;
        window.removeEventListener("message", onReady);
        resolve();
      };
      const onReady = (event: MessageEvent) => {
        if (
          event.source === iframe.contentWindow &&
          event.data &&
          event.data.type === "GOOGLY_ARTIFACT_READY"
        ) {
          done();
        }
      };
      window.addEventListener("message", onReady);
      iframe.addEventListener("load", () => window.setTimeout(done, 120), {
        once: true,
      });
      window.setTimeout(done, 4000);
      iframe.srcdoc = srcDoc;
      document.body.appendChild(iframe);
    });

    const dataUrl = await capturePngFromIframe(
      iframe,
      artifact.width,
      artifact.height,
      1
    );
    triggerDownload(dataUrl, filename);
  } finally {
    if (iframe.parentNode) {
      iframe.parentNode.removeChild(iframe);
    }
  }
}

export async function downloadArtifactHtml(artifact: ChatArtifact): Promise<void> {
  const inlined = await inlineArtifactAssets(artifact.html_code);
  const blob = new Blob([inlined], { type: "text/html;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const filename = `${slugifyFilename(artifact.title)}-v${artifact.version || 1}.html`;
  triggerDownload(url, filename);
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
