package com.olivia.tarot;

import android.os.Handler;
import android.os.Looper;
import org.json.JSONObject;
import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.List;
import javax.net.ssl.HttpsURLConnection;

/** SSE streaming chat client — calls DeepSeek API directly from the phone. */
public class LlmClient {
    public interface Callback {
        void onToken(String text);
        void onDone(String fullText);
        void onError(String err);
    }

    private final DataManager dm;
    private final Handler main = new Handler(Looper.getMainLooper());

    LlmClient(DataManager dm) { this.dm = dm; }

    public void chat(final String systemPrompt, final String userMessage,
                     final List<ChatMessage> history, final Callback cb) {
        new Thread(() -> {
            try {
                String key = dm.getApiKey();
                if (key == null || key.isEmpty()) {
                    main.post(() -> cb.onError("未设置 API 密钥，请在设置中填入 DeepSeek API Key。"));
                    return;
                }
                String endpoint = dm.getEndpoint();
                if (endpoint.isEmpty()) endpoint = "https://api.deepseek.com/v1/chat/completions";

                // Build messages array properly (JSONArray of JSONObject)
                org.json.JSONArray msgs = new org.json.JSONArray();
                JSONObject sys = new JSONObject();
                sys.put("role", "system");
                sys.put("content", systemPrompt);
                msgs.put(sys);
                for (ChatMessage h : history) {
                    JSONObject m = new JSONObject();
                    m.put("role", h.role);
                    m.put("content", h.content);
                    msgs.put(m);
                }
                JSONObject um = new JSONObject();
                um.put("role", "user");
                um.put("content", userMessage);
                msgs.put(um);

                JSONObject body = new JSONObject();
                body.put("model", "deepseek-chat");
                body.put("messages", msgs);
                body.put("stream", true);
                body.put("temperature", 0.8);
                body.put("max_tokens", 2048);

                HttpURLConnection conn = (HttpURLConnection) new URL(endpoint).openConnection();
                conn.setRequestMethod("POST");
                conn.setRequestProperty("Content-Type", "application/json");
                conn.setRequestProperty("Authorization", "Bearer " + key);
                conn.setDoOutput(true);
                conn.setConnectTimeout(15000);
                conn.setReadTimeout(60000);

                OutputStream os = conn.getOutputStream();
                os.write(body.toString().getBytes("UTF-8"));
                os.close();

                int code = conn.getResponseCode();
                if (code != 200) {
                    InputStream es = conn.getErrorStream();
                    String err = readAll(es);
                    main.post(() -> cb.onError("API 返回 " + code + ": " + err));
                    return;
                }

                // SSE: read line by line
                BufferedReader reader = new BufferedReader(
                    new InputStreamReader(conn.getInputStream(), "UTF-8"));
                StringBuilder full = new StringBuilder();
                String line;
                while ((line = reader.readLine()) != null) {
                    if (!line.startsWith("data: ")) continue;
                    String data = line.substring(6).trim();
                    if (data.equals("[DONE]")) break;
                    try {
                        JSONObject chunk = new JSONObject(data);
                        org.json.JSONArray choices = chunk.optJSONArray("choices");
                        if (choices == null || choices.length() == 0) continue;
                        JSONObject deltaObj = choices.optJSONObject(0).optJSONObject("delta");
                        if (deltaObj == null) continue;
                        String delta = deltaObj.optString("content", "");
                        if (!delta.isEmpty()) {
                            full.append(delta);
                            final String t = delta;
                            main.post(() -> cb.onToken(t));
                        }
                    } catch (Exception ignored) {}
                }
                reader.close();
                conn.disconnect();
                main.post(() -> cb.onDone(full.toString()));

            } catch (Exception e) {
                main.post(() -> cb.onError(e.getMessage()));
            }
        }).start();
    }

    private String readAll(InputStream is) {
        if (is == null) return "";
        try {
            BufferedReader r = new BufferedReader(new InputStreamReader(is, "UTF-8"));
            StringBuilder sb = new StringBuilder();
            String l;
            while ((l = r.readLine()) != null) sb.append(l);
            r.close();
            return sb.toString();
        } catch (Exception e) { return ""; }
    }

    private String esc(String s) {
        return s.replace("\\", "\\\\").replace("\"", "\\\"")
                .replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t");
    }

    public static class ChatMessage {
        public final String role;
        public final String content;
        ChatMessage(String r, String c) { role = r; content = c; }
    }
}
