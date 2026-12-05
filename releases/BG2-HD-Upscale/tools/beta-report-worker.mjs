const from = "beta@bg2hd-reports.gaurox.dev";
const to = "gaurox@hotmail.com";
const maxBytes = 1024 * 1024;

async function readReport(request) {
    const length = Number(request.headers.get("Content-Length"));
    if (!request.body || !Number.isSafeInteger(length) || length < 1 || length > maxBytes) return null;
    const reader = request.body.getReader();
    const buffer = new Uint8Array(length);
    let offset = 0;
    for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        if (offset + value.length > length) {
            await reader.cancel();
            return null;
        }
        buffer.set(value, offset);
        offset += value.length;
    }
    if (offset !== length) return null;
    try { return JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(buffer)); }
    catch { return null; }
}

export default {
    async fetch(request, env) {
        const path = new URL(request.url).pathname;
        if (request.method === "GET" && path === "/health") return Response.json({ ready: true });
        if (request.method !== "POST" || path !== "/report") return new Response(null, { status: 404 });
        if (request.headers.get("Content-Type")?.split(";", 1)[0].trim().toLowerCase() !== "application/json") {
            return new Response(null, { status: 415 });
        }
        const limit = await env.REPORT_LIMIT.limit({ key: request.headers.get("CF-Connecting-IP") || "unknown" });
        if (!limit.success) return new Response(null, { status: 429 });
        const report = await readReport(request);
        if (!report || typeof report.id !== "string" || !/^[a-f0-9]{32}$/.test(report.id) ||
            typeof report.summary !== "string" || report.summary.length > 6500 ||
            typeof report.zip !== "string" || !report.zip.startsWith("UEsDB") ||
            !/^[A-Za-z0-9+/]+={0,2}$/.test(report.zip) || report.zip.length % 4 !== 0) {
            return new Response(null, { status: 400 });
        }
        const quota = await env.DELIVERY_LIMIT.limit({ key: "bg2hd" });
        if (!quota.success) return new Response(null, { status: 429 });
        try {
            const result = await env.MAIL.send({
                from,
                to,
                subject: "[BG2 HD Beta] Report " + report.id,
                text: report.summary,
                attachments: [{
                    content: Uint8Array.from(atob(report.zip), byte => byte.charCodeAt(0)).buffer,
                    filename: "BG2HD-" + report.id + ".zip",
                    type: "application/zip",
                    disposition: "attachment",
                }],
            });
            console.log({ reportId: report.id, messageId: result.messageId });
            return Response.json({ reportId: report.id, messageId: result.messageId }, { status: 202 });
        } catch (error) {
            console.warn({ reportId: report.id, code: error.code || "mail_service_error" });
            return new Response(null, { status: 502 });
        }
    },
};
