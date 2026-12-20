package it.verificata.cci;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.print.PrintAttributes;
import android.print.PrintManager;
import android.view.View;
import android.view.Window;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;

import java.io.OutputStream;
import java.nio.charset.StandardCharsets;

/**
 * Contenitore nativo: mostra l'interfaccia (assets/index.html, la stessa della web app)
 * in una WebView, offline. Il ponte "AndroidApp" fornisce le funzioni che una WebView
 * non ha: stampa / PDF, salvataggio dell'export, colori delle barre di sistema.
 */
public class MainActivity extends Activity {
    private static final int REQ_SALVA = 1, REQ_APRI = 2;
    WebView web;
    private String testoDaSalvare;
    ValueCallback<Uri[]> sceltaFile;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        web = new WebView(this);
        web.setBackgroundColor(Color.parseColor("#0A0E16"));
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);          // modulo, tema e storico verifiche
        s.setAllowContentAccess(false);
        s.setSupportZoom(false);
        web.addJavascriptInterface(new Ponte(this), "AndroidApp");
        web.setWebViewClient(new Client(this));
        web.setWebChromeClient(new ChromeClient(this));
        setContentView(web);
        if (savedInstanceState != null) web.restoreState(savedInstanceState);
        else web.loadUrl("file:///android_asset/index.html");
    }

    /** Link esterni (http/https) aperti nel browser del telefono. */
    static final class Client extends WebViewClient {
        private final MainActivity act;
        Client(MainActivity act) { this.act = act; }
        @Override
        public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
            Uri u = r.getUrl();
            if ("file".equals(u.getScheme())) return false;
            try { act.startActivity(new Intent(Intent.ACTION_VIEW, u)); } catch (Exception e) { /* nessuna app */ }
            return true;
        }
    }

    /** Scelta del file per "Importa" (input type=file). */
    static final class ChromeClient extends WebChromeClient {
        private final MainActivity act;
        ChromeClient(MainActivity act) { this.act = act; }
        @Override
        public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> cb, FileChooserParams p) {
            if (act.sceltaFile != null) act.sceltaFile.onReceiveValue(null);
            act.sceltaFile = cb;
            Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT);
            i.addCategory(Intent.CATEGORY_OPENABLE);
            i.setType("*/*");
            i.putExtra(Intent.EXTRA_MIME_TYPES, new String[]{"application/json", "text/plain", "application/octet-stream"});
            try { act.startActivityForResult(i, REQ_APRI); }
            catch (Exception e) { act.sceltaFile = null; cb.onReceiveValue(null); return false; }
            return true;
        }
    }

    /** Metodi chiamabili da JavaScript (window.AndroidApp). */
    static final class Ponte {
        private final MainActivity act;
        Ponte(MainActivity act) { this.act = act; }
        @JavascriptInterface
        public void tema(final String t) {
            act.runOnUiThread(new Azione(act, Azione.TEMA, t, null));
        }

        @JavascriptInterface
        public void indietro() {           // la pagina non aveva finestre da chiudere
            act.runOnUiThread(new Azione(act, Azione.INDIETRO, null, null));
        }

        @JavascriptInterface
        public void stampa(final String titolo) {
            act.runOnUiThread(new Azione(act, Azione.STAMPA, titolo, null));
        }

        @JavascriptInterface
        public void salvaFile(final String nome, final String testo) {
            act.runOnUiThread(new Azione(act, Azione.SALVA, nome, testo));
        }
    }

    /** Esegue sul thread dell'interfaccia le richieste arrivate da JavaScript. */
    static final class Azione implements Runnable {
        static final int TEMA = 0, STAMPA = 1, SALVA = 2, INDIETRO = 3;
        private final MainActivity act; private final int tipo; private final String a, b;
        Azione(MainActivity act, int tipo, String a, String b) { this.act = act; this.tipo = tipo; this.a = a; this.b = b; }
        public void run() {
            if (tipo == TEMA) act.coloriBarre("light".equals(a));
            else if (tipo == STAMPA) act.avviaStampa(a);
            else if (tipo == INDIETRO) { if (act.web.canGoBack()) act.web.goBack(); else act.finish(); }
            else act.avviaSalvataggio(a, b);
        }
    }

    void avviaStampa(String titolo) {
        PrintManager pm = (PrintManager) getSystemService(Context.PRINT_SERVICE);
        String nome = (titolo == null || titolo.length() == 0) ? "Verbale verifica TA" : titolo;
        PrintAttributes attr = new PrintAttributes.Builder()
                .setMediaSize(PrintAttributes.MediaSize.ISO_A4).build();
        pm.print(nome, web.createPrintDocumentAdapter(nome), attr);
    }

    void avviaSalvataggio(String nome, String testo) {
        testoDaSalvare = testo;
        Intent i = new Intent(Intent.ACTION_CREATE_DOCUMENT);
        i.addCategory(Intent.CATEGORY_OPENABLE);
        i.setType("application/json");
        i.putExtra(Intent.EXTRA_TITLE, nome);
        try {
            startActivityForResult(i, REQ_SALVA);
        } catch (Exception e) {
            Toast.makeText(this, "Impossibile salvare il file", Toast.LENGTH_LONG).show();
        }
    }

    void coloriBarre(boolean chiaro) {
        Window w = getWindow();
        int c = chiaro ? Color.parseColor("#EEF2F8") : Color.parseColor("#0A0E16");
        w.setStatusBarColor(c);
        web.setBackgroundColor(c);
        int f = 0;
        if (chiaro && Build.VERSION.SDK_INT >= 23) f |= View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR;
        if (Build.VERSION.SDK_INT >= 26) {
            w.setNavigationBarColor(c);
            if (chiaro) f |= View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
        } else {
            w.setNavigationBarColor(Color.parseColor("#0A0E16"));  // icone sempre chiare prima di Android 8
        }
        w.getDecorView().setSystemUiVisibility(f);
    }

    @Override
    protected void onActivityResult(int req, int res, Intent data) {
        super.onActivityResult(req, res, data);
        if (req == REQ_APRI) {
            if (sceltaFile != null) {
                Uri u = (res == RESULT_OK && data != null) ? data.getData() : null;
                sceltaFile.onReceiveValue(u == null ? null : new Uri[]{u});
                sceltaFile = null;
            }
        } else if (req == REQ_SALVA) {
            String t = testoDaSalvare; testoDaSalvare = null;
            if (res != RESULT_OK || data == null || data.getData() == null || t == null) return;
            String msg;
            try (OutputStream os = getContentResolver().openOutputStream(data.getData())) {
                os.write(t.getBytes(StandardCharsets.UTF_8));
                msg = "Storico esportato";
            } catch (Exception e) {
                msg = "Errore nel salvataggio: " + e.getMessage();
            }
            web.evaluateJavascript("window.vtaToast && vtaToast(" + org.json.JSONObject.quote(msg) + ")", null);
        }
    }

    @Override
    protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        web.saveState(out);
    }

    @Override
    public void onBackPressed() {
        // prima chiude l'eventuale finestra aperta nella pagina (dettaglio causa, storico)
        web.evaluateJavascript("if (!(window.vtaIndietro && vtaIndietro())) AndroidApp.indietro();", null);
    }
}
