package kz.pricewidget;

import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Достаёт цену и адреса из текстов на экране. Без зависимостей от Android, чтобы проверять тестами. */
public final class OrderParser {
    public static final class Order {
        public double price;
        public String currency;
        public String from;
        public String to;
    }

    private static final int F = Pattern.CASE_INSENSITIVE | Pattern.UNICODE_CASE;
    private static final Pattern MONEY = Pattern.compile(
            "(?<![\\d.,])(\\d{1,3}(?:[\\s\\u00A0\\u202F\\u2009]\\d{3})+|\\d+)(?:[.,](\\d{1,2}))?[\\s\\u00A0\\u202F\\u2009]*"
            + "(₸|₽|тенге|тнг|тг|руб|KZT|RUB)(?!\\p{L})(?!\\.?\\s*/)", F);
    private static final Pattern MARKER = Pattern.compile(
            "(?<!\\p{L})(улица|ул|проспект|просп|пр-т|пр-кт|переулок|пер|микрорайон|мкр-н|мкрн|мкр|м-н|шоссе|бульвар|б-р"
            + "|площадь|набережная|наб|тракт|трасса|проезд|квартал|посёлок|поселок|село|жк|трц|тц|аэропорт|вокзал|автовокзал"
            + "|көшесі|даңғылы|шағын ауданы|ықшам ауданы|тұйық көшесі|әуежай|әуежайы)(?!\\p{L})", F);
    private static final Pattern NAME_COMMA_HOUSE = Pattern.compile(
            "^\\d*[-\\s]?\\p{L}[\\p{L}\\d .\\-«»\"]*,\\s*\\d{1,4}\\s?\\p{L}?(?:[/к]\\d+\\p{L}?)?(?:,.*)?$", F);
    private static final Pattern NOT_ADDRESS = Pattern.compile(
            "(?<!\\p{L})(км|мин|сек|м/с|км/ч|мин\\.|рейтинг|активность|тариф|комиссия|заказов|заказа)(?!\\p{L})|\\d{1,2}:\\d{2}|%", F);

    private OrderParser() {}

    static Matcher money(String s) {
        Matcher m = MONEY.matcher(s);
        return m.find() ? m : null;
    }

    public static boolean hasMoney(List<String> texts) {
        for (String s : texts) if (money(s) != null) return true;
        return false;
    }

    static boolean isAddress(String s) {
        if (s.length() < 4 || s.length() > 120 || money(s) != null || NOT_ADDRESS.matcher(s).find()) return false;
        return MARKER.matcher(s).find() || NAME_COMMA_HOUSE.matcher(s).matches();
    }

    /** null, если это не карточка заказа. to == null, если адрес назначения не показан. */
    public static Order parse(List<String> screen) {
        List<String> t = new ArrayList<>();
        for (String raw : screen)
            for (String line : raw.split("\\n")) {
                String s = line.trim();
                if (!s.isEmpty()) t.add(s);
            }
        int first = -1;
        Order o = new Order();
        for (int i = 0; i < t.size(); i++) {
            String s = t.get(i);
            if (!isAddress(s)) continue;
            if (o.from == null) { o.from = s; first = i; }
            else if (!s.equalsIgnoreCase(o.from)) o.to = s; // последний адрес = конец маршрута
        }
        if (first < 0) return null;
        // На экране может быть и баланс, и доход за день: берём сумму, ближайшую к адресу.
        int best = Integer.MAX_VALUE;
        for (int i = 0; i < t.size(); i++) {
            Matcher m = money(t.get(i));
            if (m == null || Math.abs(i - first) >= best) continue;
            best = Math.abs(i - first);
            o.price = Double.parseDouble(m.group(1).replaceAll("\\D", "") + (m.group(2) == null ? "" : "." + m.group(2)));
            o.currency = m.group(3).equals("₽") || m.group(3).toLowerCase().startsWith("ru")
                    || m.group(3).toLowerCase().startsWith("руб") ? "₽" : "₸";
        }
        return best == Integer.MAX_VALUE ? null : o;
    }
}
