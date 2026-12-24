package kz.pricewidget;

import android.app.Activity;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.Uri;
import android.os.Bundle;
import android.provider.Settings;
import android.text.InputType;
import android.view.View;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Spinner;
import android.widget.TextView;
import android.widget.Toast;
import java.util.LinkedHashMap;
import java.util.Map;

public class MainActivity extends Activity {
    private static final String[] CLASS_IDS = {"econom", "business", "comfortplus", "minivan"};
    private static final String[] CLASS_NAMES = {"Эконом", "Комфорт", "Комфорт+", "Минивэн"};
    private LinearLayout box;
    private SharedPreferences p;
    private TextView status;
    private final Map<String, EditText> fields = new LinkedHashMap<>();
    private Spinner tariff;

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        p = PriceClient.prefs(this);
        int pad = (int) (16 * getResources().getDisplayMetrics().density);
        box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(pad, pad, pad, pad);
        ScrollView sv = new ScrollView(this);
        sv.addView(box);
        setContentView(sv);

        head("1. Включить виджет");
        status = text("");
        button("Открыть «Специальные возможности»", new Runnable() { public void run() {
            startActivity(new Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS));
        }});
        text("Если переключатель серый: нажмите кнопку ниже → ⋮ справа вверху → «Разрешить ограниченные настройки».");
        button("О приложении", new Runnable() { public void run() {
            startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + getPackageName())));
        }});
        button("Показать пример виджета", new Runnable() { public void run() {
            if (OrderService.live == null) toast("Сначала включите службу"); else OrderService.live.demo();
        }});

        head("2. Настройки");
        field("city", "Город, например: Алматы", InputType.TYPE_CLASS_TEXT);
        text("Тариф");
        tariff = new Spinner(this);
        tariff.setAdapter(new ArrayAdapter<>(this, android.R.layout.simple_spinner_dropdown_item, CLASS_NAMES));
        for (int i = 0; i < CLASS_IDS.length; i++) if (CLASS_IDS[i].equals(p.getString("class", "econom"))) tariff.setSelection(i);
        box.addView(tariff);
        text("Ключ Яндекса (API прогноза стоимости) — для настоящей цены");
        field("clid", "clid", InputType.TYPE_CLASS_TEXT);
        field("key", "apikey", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        text("Свой тариф — примерный расчёт, пока нет ключа. Это НЕ цена Яндекс Go.");
        field("base", "Подача", InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_FLAG_DECIMAL);
        field("perKm", "Цена за 1 км", InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_FLAG_DECIMAL);
        button("Сохранить", new Runnable() { public void run() { save(); toast("Сохранено"); }});

        head("3. Проверить цену вручную");
        text("Цена Яндекса примерная: она может измениться из-за спроса и наличия свободных машин.");
        final EditText from = plain("Откуда"), to = plain("Куда");
        final TextView out = text("");
        button("Узнать цену", new Runnable() { public void run() {
            save();
            out.setText("Ищу…");
            final String a = from.getText().toString().trim(), z = to.getText().toString().trim();
            if (a.isEmpty() || z.isEmpty()) { out.setText("Введите оба адреса"); return; }
            new Thread() { @Override public void run() {
                String s;
                try {
                    PriceClient.Result r = PriceClient.quote(MainActivity.this, a, z);
                    s = (r.official ? "Яндекс Go: " : "Расчёт по своему тарифу: ≈") + OrderService.money(r.price) + " " + r.currency
                            + "\n" + r.from + " → " + r.to + (r.note.isEmpty() ? "" : "\n" + r.note);
                } catch (PriceClient.UserError e) { s = e.getMessage(); }
                catch (RuntimeException e) { s = "Сбой запроса цены"; }
                final String fs = s;
                runOnUiThread(new Runnable() { public void run() { out.setText(fs); }});
            }}.start();
        }});

        head("4. Если заказ не распознаётся");
        text("После заказа нажмите кнопку и пришлите текст разработчику. Перед отправкой удалите имена и телефоны.");
        button("Скопировать текст последних экранов", new Runnable() { public void run() {
            if (OrderService.snapshots.isEmpty()) { toast("Пока ничего не прочитано"); return; }
            StringBuilder s = new StringBuilder();
            for (String x : OrderService.snapshots) s.append(x).append("-----\n");
            ((ClipboardManager) getSystemService(CLIPBOARD_SERVICE)).setPrimaryClip(ClipData.newPlainText("Экраны", s));
            toast("Скопировано");
        }});
    }

    @Override protected void onResume() {
        super.onResume();
        status.setText(OrderService.live != null ? "✅ Служба включена" : "❌ Служба выключена. Найдите в списке «Цена Go» и включите.");
    }

    @Override protected void onPause() { save(); super.onPause(); }

    private void save() {
        SharedPreferences.Editor e = p.edit();
        for (Map.Entry<String, EditText> f : fields.entrySet()) e.putString(f.getKey(), f.getValue().getText().toString().trim());
        e.putString("class", CLASS_IDS[Math.max(0, tariff.getSelectedItemPosition())]).apply();
    }

    private void toast(String s) { Toast.makeText(this, s, Toast.LENGTH_SHORT).show(); }

    private void head(String s) { TextView t = text(s); t.setTextSize(20); t.setPadding(0, 40, 0, 8); }

    private TextView text(String s) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextSize(15);
        box.addView(t);
        return t;
    }

    private EditText plain(String hint) {
        EditText e = new EditText(this);
        e.setHint(hint);
        e.setSingleLine();
        e.setSaveEnabled(false);
        box.addView(e);
        return e;
    }

    private void field(String key, String hint, int type) {
        text(hint);
        EditText e = plain("");
        e.setInputType(type);
        e.setText(p.getString(key, ""));
        fields.put(key, e);
    }

    private void button(String s, final Runnable r) {
        Button b = new Button(this);
        b.setText(s);
        b.setAllCaps(false);
        b.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { r.run(); }});
        box.addView(b);
    }
}
