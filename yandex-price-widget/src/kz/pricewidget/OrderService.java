package kz.pricewidget;

import android.accessibilityservice.AccessibilityService;
import android.graphics.Color;
import android.graphics.PixelFormat;
import android.graphics.drawable.GradientDrawable;
import android.os.Handler;
import android.os.Looper;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowManager;
import android.view.accessibility.AccessibilityEvent;
import android.view.accessibility.AccessibilityNodeInfo;
import android.view.accessibility.AccessibilityWindowInfo;
import android.widget.TextView;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Читает экран Яндекс Про и рисует виджет. Сам ничего не нажимает. */
public class OrderService extends AccessibilityService {
    private static final String PRO = "ru.yandex.taximeter";
    private static final long REPEAT_MS = 3 * 60_000;
    static OrderService live;
    /** Последние экраны с суммой — только в памяти, для настройки распознавания. */
    static final ArrayDeque<String> snapshots = new ArrayDeque<>();

    private final Handler ui = new Handler(Looper.getMainLooper());
    private final ExecutorService bg = Executors.newSingleThreadExecutor();
    private WindowManager wm;
    private WindowManager.LayoutParams lp;
    private TextView view;
    private boolean collapsed, scheduled;
    private String full = "";
    private String lastKey = "";
    private long lastAt;
    private OrderParser.Order order;
    private PriceClient.Result result;
    private String error;

    private final Runnable scan = new Runnable() {
        @Override public void run() { scheduled = false; scanScreen(); }
    };

    @Override protected void onServiceConnected() {
        live = this;
        wm = (WindowManager) getSystemService(WINDOW_SERVICE);
        showWidget();
        full = "Жду заказ…";
        render();
    }

    @Override public void onAccessibilityEvent(AccessibilityEvent e) {
        // Экран меняется часто (таймер, карта): читаем не чаще раза в 400 мс.
        if (scheduled) return;
        scheduled = true;
        ui.postDelayed(scan, 400);
    }

    @Override public void onInterrupt() {}

    @Override public void onDestroy() {
        live = null;
        ui.removeCallbacksAndMessages(null);
        bg.shutdownNow();
        if (view != null) wm.removeView(view);
        super.onDestroy();
    }

    private void scanScreen() {
        List<String> texts = new ArrayList<>();
        for (AccessibilityWindowInfo w : getWindows()) {
            AccessibilityNodeInfo root = w.getRoot();
            if (root != null && PRO.contentEquals(String.valueOf(root.getPackageName()))) collect(root, texts, 0);
        }
        if (!OrderParser.hasMoney(texts)) return;
        remember(texts);
        OrderParser.Order o = OrderParser.parse(texts);
        if (o == null) return;
        final String key = o.from + "|" + o.to;
        long now = System.currentTimeMillis();
        if (key.equals(lastKey) && now - lastAt < REPEAT_MS) {
            if (order.price != o.price) { order = o; showOrder(); }
            return;
        }
        lastKey = key;
        lastAt = now;
        order = o;
        result = null;
        error = o.to == null ? "Яндекс Про не показал адрес назначения" : null;
        showOrder();
        if (o.to != null) query(key, o.from, o.to);
    }

    private void query(final String key, final String from, final String to) {
        bg.execute(new Runnable() {
            @Override public void run() {
                PriceClient.Result r = null;
                String err = null;
                try { r = PriceClient.quote(OrderService.this, from, to); }
                catch (PriceClient.UserError e) { err = e.getMessage(); }
                catch (RuntimeException e) { err = "Сбой запроса цены"; }
                final PriceClient.Result fr = r;
                final String fe = err;
                ui.post(new Runnable() {
                    @Override public void run() {
                        if (!key.equals(lastKey)) return; // уже пришёл другой заказ
                        result = fr;
                        error = fe;
                        showOrder();
                    }
                });
            }
        });
    }

    private void showOrder() {
        full = describe(order, result, error);
        collapsed = false;
        render();
    }

    static String describe(OrderParser.Order o, PriceClient.Result r, String err) {
        StringBuilder s = new StringBuilder("Про: " + money(o.price) + " " + o.currency);
        if (err != null) return s.append("\n").append(err).toString();
        if (r == null) return s.append("\nGo: ищу цену…").toString();
        String cur = r.currency.isEmpty() ? o.currency : r.currency;
        s.append(r.official ? "\nGo: " : "\nРасчёт: ≈").append(money(r.price)).append(" ").append(cur);
        if (cur.equals(o.currency)) {
            double d = r.price - o.price;
            s.append("\nРазница: ").append(d > 0 ? "+" : "").append(money(d))
             .append(String.format(Locale.US, " (%+.0f%%)", d / r.price * 100));
        }
        if (!r.note.isEmpty()) s.append("\n").append(r.note);
        return s.toString();
    }

    static String money(double v) { return String.format(Locale.US, "%,.0f", v).replace(',', ' '); }

    private static void collect(AccessibilityNodeInfo n, List<String> out, int depth) {
        if (n == null || depth > 60 || !n.isVisibleToUser()) return;
        CharSequence t = n.getText();
        if (t == null || t.length() == 0) t = n.getContentDescription();
        if (t != null && t.length() > 0) out.add(t.toString());
        for (int i = 0; i < n.getChildCount(); i++) collect(n.getChild(i), out, depth + 1);
    }

    private static void remember(List<String> texts) {
        StringBuilder b = new StringBuilder();
        for (String t : texts) b.append(t).append('\n');
        String s = b.toString();
        if (snapshots.contains(s)) return;
        snapshots.addLast(s);
        while (snapshots.size() > 8) snapshots.removeFirst();
    }

    private void showWidget() {
        final float d = getResources().getDisplayMetrics().density;
        view = new TextView(this);
        view.setTextColor(Color.WHITE);
        view.setTextSize(17);
        view.setPadding((int) (14 * d), (int) (10 * d), (int) (14 * d), (int) (10 * d));
        view.setMaxWidth((int) (270 * d));
        GradientDrawable bgd = new GradientDrawable();
        bgd.setColor(0xEE1E2430);
        bgd.setCornerRadius(16 * d);
        view.setBackground(bgd);
        lp = new WindowManager.LayoutParams(WindowManager.LayoutParams.WRAP_CONTENT, WindowManager.LayoutParams.WRAP_CONTENT,
                WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE | WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL,
                PixelFormat.TRANSLUCENT);
        lp.gravity = Gravity.TOP | Gravity.START;
        lp.x = PriceClient.prefs(this).getInt("x", (int) (12 * d));
        lp.y = PriceClient.prefs(this).getInt("y", (int) (90 * d));
        view.setOnTouchListener(new View.OnTouchListener() {
            float rx, ry; int sx, sy; boolean moved;
            @Override public boolean onTouch(View v, MotionEvent e) {
                switch (e.getAction()) {
                    case MotionEvent.ACTION_DOWN:
                        rx = e.getRawX(); ry = e.getRawY(); sx = lp.x; sy = lp.y; moved = false;
                        return true;
                    case MotionEvent.ACTION_MOVE:
                        float dx = e.getRawX() - rx, dy = e.getRawY() - ry;
                        if (Math.abs(dx) + Math.abs(dy) > 12 * d) moved = true;
                        if (moved) {
                            lp.x = Math.max(0, sx + (int) dx);
                            lp.y = Math.max(0, sy + (int) dy);
                            wm.updateViewLayout(view, lp);
                        }
                        return true;
                    case MotionEvent.ACTION_UP:
                        if (moved) PriceClient.prefs(OrderService.this).edit().putInt("x", lp.x).putInt("y", lp.y).apply();
                        else { collapsed = !collapsed; render(); }
                        return true;
                }
                return false;
            }
        });
        wm.addView(view, lp);
    }

    private void render() { if (view != null) view.setText(collapsed ? "₸" : full); }

    /** Пример карточки, чтобы проверить вид и место виджета. */
    void demo() {
        OrderParser.Order o = new OrderParser.Order();
        o.price = 1500; o.currency = "₸";
        PriceClient.Result r = new PriceClient.Result();
        r.price = 2000; r.currency = "₸"; r.official = true; r.note = "ПРИМЕР, не настоящая цена";
        lastKey = "";
        full = describe(o, r, null);
        collapsed = false;
        render();
    }
}
