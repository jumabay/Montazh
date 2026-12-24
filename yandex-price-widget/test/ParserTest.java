import java.util.Arrays;
import kz.pricewidget.OrderParser;

public class ParserTest {
    static void eq(Object a, Object b) { if (!String.valueOf(a).equals(String.valueOf(b))) throw new AssertionError(a + " != " + b); }
    static OrderParser.Order p(String... s) { return OrderParser.parse(Arrays.asList(s)); }
    public static void main(String[] x) {
        OrderParser.Order o = p("12 500 ₸", "Сегодня", "Эконом", "1 450 ₸", "4 мин • 1,2 км", "улица Абая, 10", "проспект Достык, 5к2", "Принять");
        eq(o.price, 1450.0); eq(o.currency, "₸"); eq(o.from, "улица Абая, 10"); eq(o.to, "проспект Достык, 5к2");
        o = p("~1\u00A0200\u00A0₸", "Толе би, 59\nЗакрыть", "Аэропорт Алматы");
        eq(o.price, 1200.0); eq(o.from, "Толе би, 59"); eq(o.to, "Аэропорт Алматы");
        o = p("350,50 ₽", "Ленина, 7А");
        eq(o.price, 350.5); eq(o.currency, "₽"); eq(o.to, null);
        o = p("120 ₸/км", "900 тг", "Абай көшесі 12", "мкр Самал-2, 33");
        eq(o.price, 900.0); eq(o.to, "мкр Самал-2, 33");
        eq(p("12 500 ₸", "Баланс", "Активность 95"), null);
        eq(p("улица Абая, 10", "5 мин"), null);
        System.out.println("parser tests OK");
    }
}
