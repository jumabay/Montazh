package kz.pricewidget;

import android.content.Context;
import android.content.SharedPreferences;
import android.location.Address;
import android.location.Geocoder;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.util.List;
import java.util.Locale;
import org.json.JSONArray;
import org.json.JSONObject;

/** Адрес -> координаты -> цена. Вызывать только в фоновом потоке. */
final class PriceClient {
    static final class Result {
        double price;
        String currency = "";
        boolean official; // true — ответ Яндекса, false — расчёт по тарифу из настроек
        String note = "";
        String from, to;  // как адреса понял геокодер
    }

    /** Ошибка с текстом, который можно показать пользователю. */
    static final class UserError extends Exception {
        UserError(String m) { super(m); }
    }

    static SharedPreferences prefs(Context c) { return c.getSharedPreferences("settings", Context.MODE_PRIVATE); }

    static Result quote(Context c, String from, String to) throws UserError {
        SharedPreferences p = prefs(c);
        String city = p.getString("city", "").trim();
        if (city.isEmpty()) throw new UserError("Укажите город в настройках");
        String clid = p.getString("clid", "").trim(), key = p.getString("key", "").trim();
        double perKm = num(p, "perKm");
        boolean haveKey = !clid.isEmpty() && !key.isEmpty();
        if (!haveKey && perKm <= 0) throw new UserError("Нет ключа Яндекса и своего тарифа — заполните настройки");

        Address a = geocode(c, city, from), b = geocode(c, city, to);
        Result r;
        if (haveKey) {
            try {
                r = official(clid, key, p.getString("class", "econom"), a, b);
            } catch (UserError e) {
                if (perKm <= 0) throw e;
                r = estimate(p, a, b);
                r.note = e.getMessage();
            }
        } else r = estimate(p, a, b);
        r.from = label(a);
        r.to = label(b);
        return r;
    }

    private static String label(Address a) {
        String s = a.getMaxAddressLineIndex() >= 0 ? a.getAddressLine(0) : null;
        return s != null ? s : a.getLatitude() + ", " + a.getLongitude();
    }

    private static Address geocode(Context c, String city, String text) throws UserError {
        if (!Geocoder.isPresent()) throw new UserError("На телефоне нет службы поиска адресов (Google)");
        try {
            List<Address> l = new Geocoder(c, new Locale("ru")).getFromLocationName(text + ", " + city, 1);
            if (l == null || l.isEmpty()) throw new UserError("Адрес не найден: " + text);
            return l.get(0);
        } catch (IOException e) {
            throw new UserError("Поиск адреса недоступен, проверьте интернет");
        }
    }

    /** Официальный API прогноза стоимости Яндекс Такси. */
    private static Result official(String clid, String key, String cls, Address a, Address b) throws UserError {
        HttpURLConnection h = null;
        try {
            String rll = String.format(Locale.US, "%.6f,%.6f~%.6f,%.6f",
                    a.getLongitude(), a.getLatitude(), b.getLongitude(), b.getLatitude());
            h = (HttpURLConnection) new URL("https://taxi-routeinfo.taxi.yandex.net/taxi_info?clid=" + enc(clid)
                    + "&rll=" + enc(rll) + "&class=" + enc(cls) + "&lang=ru").openConnection();
            h.setConnectTimeout(5000);
            h.setReadTimeout(6000);
            h.setRequestProperty("YaTaxi-Api-Key", key);
            h.setRequestProperty("Accept", "application/json");
            int code = h.getResponseCode();
            if (code == 401 || code == 403) throw new UserError("Яндекс не принял ключ (clid / apikey)");
            if (code == 429) throw new UserError("Превышен лимит запросов к Яндексу");
            if (code == 204) throw new UserError("Яндекс не даёт цену для этого маршрута");
            if (code != 200) throw new UserError("Яндекс ответил ошибкой " + code);
            String body = read(h.getInputStream()).trim();
            // По документации пустой ответ 200 = тариф не поддерживается в этом регионе.
            if (body.isEmpty()) throw new UserError("Этот тариф недоступен в вашем регионе");
            JSONObject j = new JSONObject(body);
            JSONArray opts = j.optJSONArray("options");
            JSONObject o = opts == null ? null : opts.optJSONObject(0);
            double price = o == null ? 0 : o.optDouble("price", 0);
            if (!(price > 0)) throw new UserError("Яндекс не вернул цену для этого тарифа");
            Result r = new Result();
            r.price = price;
            String cur = j.optString("currency");
            r.currency = cur.equals("KZT") ? "₸" : cur.equals("RUB") ? "₽" : cur;
            r.official = true;
            return r;
        } catch (IOException e) {
            throw new UserError("Нет связи с Яндексом");
        } catch (org.json.JSONException e) {
            throw new UserError("Непонятный ответ Яндекса");
        } finally {
            if (h != null) h.disconnect();
        }
    }

    private static Result estimate(SharedPreferences p, Address a, Address b) {
        double la1 = Math.toRadians(a.getLatitude()), la2 = Math.toRadians(b.getLatitude());
        double dLa = la2 - la1, dLo = Math.toRadians(b.getLongitude() - a.getLongitude());
        double x = Math.pow(Math.sin(dLa / 2), 2) + Math.cos(la1) * Math.cos(la2) * Math.pow(Math.sin(dLo / 2), 2);
        double km = 6371 * 2 * Math.asin(Math.sqrt(x)) * 1.35; // 1.35 — поправка прямой линии на дороги
        Result r = new Result();
        r.price = Math.round(num(p, "base") + num(p, "perKm") * km);
        r.note = String.format(Locale.US, "≈ %.1f км", km);
        return r;
    }

    private static double num(SharedPreferences p, String k) {
        try { return Double.parseDouble(p.getString(k, "").trim().replace(',', '.')); }
        catch (NumberFormatException e) { return 0; }
    }

    private static String enc(String s) throws IOException { return URLEncoder.encode(s, "UTF-8"); }

    private static String read(InputStream in) throws IOException {
        ByteArrayOutputStream o = new ByteArrayOutputStream();
        byte[] buf = new byte[4096];
        for (int n; (n = in.read(buf)) > 0; ) o.write(buf, 0, n);
        return o.toString("UTF-8");
    }
}
