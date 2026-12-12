"""person — человек в кадре: лицо, трекинг, сегментация, авто-кадрирование 9:16,
текст/графика за человеком, обводка и свечение силуэта, размытие и затемнение фона,
параллакс, динамические наезды на лицо. Внешность не меняется: цвет и пиксели человека 1:1.
"""
import json
import math
import os
import subprocess

import numpy as np

from . import core as C

MODELS = os.path.join(C.SKILLS, "montazh-pro", "models")
AW, AH = 270, 480          # разрешение маски человека


class Vision:
    def __init__(self):
        import mediapipe as mp
        from mediapipe.tasks.python import vision, BaseOptions
        self.mp = mp
        self.face = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=os.path.join(MODELS, "face_landmarker.task")), num_faces=1))
        self.seg = vision.ImageSegmenter.create_from_options(vision.ImageSegmenterOptions(
            base_options=BaseOptions(model_asset_path=os.path.join(MODELS, "selfie_multiclass.tflite")),
            output_category_mask=False, output_confidence_masks=True))

    def img(self, rgb):
        return self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))

    def face_box(self, rgb):
        """bbox лица + глаза/рот (для запрета перекрытия)"""
        h, w = rgb.shape[:2]
        r = self.face.detect(self.img(rgb))
        if not r.face_landmarks:
            return None
        lm = r.face_landmarks[0]
        xs = [p.x * w for p in lm]
        ys = [p.y * h for p in lm]
        return [min(xs), min(ys), max(xs), max(ys)]

    def alpha(self, rgb):
        r = self.seg.segment(self.img(rgb))
        bg = r.confidence_masks[0].numpy_view()
        a = 1.0 - bg.astype(np.float32)
        return a[:, :, 0] if a.ndim == 3 else a


def probe(path):
    j = json.loads(C.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height:stream_side_data=rotation:format=duration", "-of", "json", path]))
    st = j["streams"][0]
    w, h = st["width"], st["height"]
    rot = 0
    for sd in st.get("side_data_list", []) or []:
        rot = int(sd.get("rotation", 0) or 0)
    if abs(rot) in (90, 270):
        w, h = h, w
    return w, h, float(j["format"]["duration"])


def prepare(src, segs, wd):
    """монтаж по EDL + авто-кадрирование 9:16 по лицу + маски человека + лица → base.mp4, alpha.npy, faces.json"""
    import cv2
    os.makedirs(wd, exist_ok=True)
    w, h, dur = probe(src)
    if w / h > C.W / C.H:
        sh = C.H
        sw = int(round(w * C.H / h / 2) * 2)
    else:
        sw = C.W
        sh = int(round(h * C.W / w / 2) * 2)
    parts, labels = [], []
    for i, (a, b) in enumerate(segs):
        parts.append("[0:v]trim=start=%.3f:end=%.3f,setpts=PTS-STARTPTS[v%d];[0:a]atrim=start=%.3f:end=%.3f,asetpts=PTS-STARTPTS[a%d]"
                     % (a, b, i, a, b, i))
        labels.append("[v%d][a%d]" % (i, i))
    fc = ";".join(parts) + ";%sconcat=n=%d:v=1:a=1[vc][ac];[vc]fps=%d,scale=%d:%d:flags=lanczos[v]" % (
        "".join(labels), len(segs), C.FPS, sw, sh)
    cut = os.path.join(wd, "cut.mp4")
    C.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-filter_complex", fc, "-map", "[v]", "-map", "[ac]",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-c:a", "pcm_s16le", cut.replace(".mp4", ".mov")])
    cut = cut.replace(".mp4", ".mov")
    C.run(["ffmpeg", "-v", "error", "-y", "-i", cut, "-vn", "-ac", "1", "-ar", "48000", os.path.join(wd, "voice_raw.wav")])
    vis = Vision()
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", cut, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    n = sw * sh * 3
    faces, cx = [], []
    frames_alpha = []
    tmp_frames = os.path.join(wd, "frames.raw")
    with open(tmp_frames, "wb") as fout:
        i = 0
        while True:
            buf = dec.stdout.read(n)
            if len(buf) < n:
                break
            fr = np.frombuffer(buf, np.uint8).reshape(sh, sw, 3)
            fout.write(buf)
            small = cv2.resize(fr, (sw // 4, sh // 4), interpolation=cv2.INTER_AREA)
            fb = vis.face_box(small) if i % 2 == 0 or not faces else None
            if fb:
                fb = [v * 4 for v in fb]
            elif faces:
                fb = faces[-1]
            faces.append(fb)
            cx.append((fb[0] + fb[2]) / 2 if fb else sw / 2)
            i += 1
    dec.wait()
    nf = len(faces)
    # плавное авто-кадрирование по центру лица
    cxs = np.array(cx, np.float32)
    if nf > 5:
        k = np.ones(31) / 31
        cxs = np.convolve(np.pad(cxs, 15, mode="edge"), k, "valid")
    x0s = np.clip(cxs - C.W / 2, 0, sw - C.W).astype(int) if sw > C.W else np.zeros(nf, int)
    y0 = int(max(0, min(sh - C.H, (sh - C.H) * 0.35))) if sh > C.H else 0
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (C.W, C.H),
                            "-r", str(C.FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-g", "15",
                            "-pix_fmt", "yuv420p", os.path.join(wd, "base.mp4")], stdin=subprocess.PIPE)
    alpha = np.lib.format.open_memmap(os.path.join(wd, "alpha.npy"), "w+", np.uint8, (nf, AH, AW))
    out_faces = []
    with open(tmp_frames, "rb") as fin:
        for i in range(nf):
            fr = np.frombuffer(fin.read(n), np.uint8).reshape(sh, sw, 3)
            crop = fr[y0:y0 + C.H, x0s[i]:x0s[i] + C.W]
            enc.stdin.write(np.ascontiguousarray(crop).tobytes())
            a = vis.alpha(cv2.resize(crop, (AW * 2, AH * 2), interpolation=cv2.INTER_AREA))
            alpha[i] = (cv2.resize(a, (AW, AH)) * 255).astype(np.uint8)
            fb = faces[i]
            out_faces.append([fb[0] - x0s[i], fb[1] - y0, fb[2] - x0s[i], fb[3] - y0] if fb else None)
    enc.stdin.close()
    enc.wait()
    alpha.flush()
    os.remove(tmp_frames)
    C.jsave(os.path.join(wd, "faces.json"), out_faces)
    found = sum(1 for f in out_faces if f)
    print("человек: кадров %d, лицо найдено в %d%%, маска сегментации готова" % (nf, found * 100 // max(1, nf)))
    return {"base": os.path.join(wd, "base.mp4"), "frames": nf}


class Person:
    def __init__(self, wd, style, level=5):
        import cv2
        self.wd, self.st, self.level = wd, style, level
        self.alpha = np.load(os.path.join(wd, "alpha.npy"), mmap_mode="r")
        self.faces = C.jload(os.path.join(wd, "faces.json"))
        last = None
        for i, f in enumerate(self.faces):      # заполнить пропуски
            if f:
                last = f
            elif last:
                self.faces[i] = last
        first = next((f for f in self.faces if f), [400, 600, 680, 960])
        self.faces = [f or first for f in self.faces]
        self.n = len(self.faces)
        tlp = os.path.join(wd, "timeline.json")
        self.speech_end = C.jload(tlp)["scenes"][-1]["speech_e"] if os.path.exists(tlp) else 1e9
        self.cap = None
        self.last = -1
        self.cur = None
        self.cv2 = cv2
        self._person = None

    def idx(self, t):
        return int(C.clamp(round(t * C.FPS), 0, self.n - 1))

    def face(self, t):
        return self.faces[self.idx(t)]

    def head_top(self, f):
        return f[1] - 0.42 * (f[3] - f[1])

    def head_zone_blocked(self, s, e):
        return True                              # заголовок за головой — фирменный эффект режима

    def sub_y(self):
        chin = float(np.median([f[3] for f in self.faces]))
        return int(C.clamp(max(C.SUB_CY, chin + 150), C.SUB_Y0 + 40, 1250))

    def sub_clear(self, t0, t1):
        fs = self.faces[self.idx(t0):self.idx(t1) + 1] or [self.face(t0)]
        return float(max(f[3] + 0.08 * (f[3] - f[1]) for f in fs))

    def behind_head_y(self, t0, t1, h=160, lh=160):
        """центр заголовка: голова (по самой высокой точке за сцену) закрывает только низ последней строки"""
        fs = self.faces[self.idx(t0):self.idx(t1) + 1] or [self.face(t0)]
        top = float(np.min([self.head_top(f) for f in fs]))
        cy = top + lh * 0.30 - h / 2
        return int(C.clamp(cy, C.SAFE_T + h / 2 + 10, C.HEAD_Y1 + 40))

    def hero_slot(self, t0, spec):
        """место для графики: сбоку от лица или внизу, никогда на лице"""
        f = self.face(t0)
        fw = f[2] - f[0]
        cy = (f[1] + f[3]) / 2
        left_free = f[0] - 40 - C.SAFE_L
        right_free = C.SAFE_R - (f[2] + 40)
        g = spec.get("g")
        if g == "phone":
            side = "right" if right_free >= left_free else "left"
            x = (f[2] + 40 + C.SAFE_R) / 2 if side == "right" else (C.SAFE_L + f[0] - 40) / 2
            return {"x": x, "y": cy + fw * 0.6, "fit": (max(180, max(left_free, right_free)), 460), "layer": "front"}
        slot = getattr(self, "_slot", 0)
        self._slot = slot + 1
        # человек наклонился → субтитр опускается ниже подбородка и занимает нижний слот: графику — вбок
        sub_low = self.sub_clear(spec.get("s", t0), spec.get("e", t0 + 2)) > self.sub_y() - 125
        if (slot % 2 == 0 or sub_low) and max(left_free, right_free) >= 200:
            side = "right" if right_free >= left_free else "left"
            free = max(left_free, right_free)
            x = (f[2] + 40 + C.SAFE_R) / 2 if side == "right" else (C.SAFE_L + f[0] - 40) / 2
            return {"x": x, "y": cy, "fit": (free, 380), "layer": "front",
                    "enter": "slide_right" if side == "right" else "slide_left"}
        if sub_low:
            return {"x": 540, "y": 1462, "fit": (700, 150), "layer": "front", "enter": "slide_up"}
        return {"x": 540, "y": 1385, "fit": (820, 210), "layer": "front", "enter": "slide_up"}

    def _read(self, i):
        cv2 = self.cv2
        if self.cap is None:
            self.cap = cv2.VideoCapture(os.path.join(self.wd, "base.mp4"))
        if i != self.last:
            if i != self.last + 1:
                self.cap.set(cv2.CAP_PROP_POS_FRAMES, i)
            ok, fr = self.cap.read()
            if ok:
                self.cur = np.ascontiguousarray(fr[:, :, ::-1])
            self.last = i
        return self.cur

    def accent(self, t, d):
        """0..1 — идёт важное слово (затемнение и размытие фона)"""
        best = 0.0
        for w in d.words:
            if w.get("a") and w["s"] - 0.4 <= t <= w["e"] + 0.6:
                best = max(best, min(1.0, (t - w["s"] + 0.4) / 0.4, (w["e"] + 0.6 - t) / 0.4))
        return best

    def layers(self, t, cam_scale, k, d):
        cv2 = self.cv2
        i = self.idx(t)
        fr = self._read(i)
        a = cv2.resize(self.alpha[i].astype(np.float32) / 255.0, (C.W, C.H), interpolation=cv2.INTER_LINEAR)
        a = cv2.GaussianBlur(a, (0, 0), 2.0)
        a = np.clip((a - 0.25) / 0.5, 0, 1)
        f = self.face(t)
        fcx, fcy = (f[0] + f[2]) / 2, (f[1] + f[3]) / 2
        # наезд камеры на лицо; фон двигается сильнее (параллакс / глубина)
        sp = cam_scale
        sb = 1 + (cam_scale - 1) * 1.6 + 0.02
        Mp = np.float32([[sp, 0, (1 - sp) * fcx], [0, sp, (1 - sp) * fcy]])
        Mb = np.float32([[sb, 0, (1 - sb) * fcx], [0, sb, (1 - sb) * fcy]])
        person = cv2.warpAffine(fr, Mp, (C.W, C.H), borderMode=cv2.BORDER_REFLECT) if abs(sp - 1) > 1e-3 else fr.copy()
        a = cv2.warpAffine(a, Mp, (C.W, C.H)) if abs(sp - 1) > 1e-3 else a
        bg = cv2.warpAffine(fr, Mb, (C.W, C.H), borderMode=cv2.BORDER_REFLECT)
        acc = self.accent(t, d) if self.level >= 3 else 0.0
        blur_amt = {1: 0.0, 2: 0.25, 3: 0.45, 4: 0.6, 5: 0.7}[self.level] + 0.3 * acc
        if blur_amt > 0:
            sm = cv2.resize(bg, (C.W // 4, C.H // 4), interpolation=cv2.INTER_AREA)
            sm = cv2.GaussianBlur(sm, (0, 0), 4)
            bl = cv2.resize(sm, (C.W, C.H), interpolation=cv2.INTER_LINEAR)
            bg = cv2.addWeighted(bg, 1 - min(1, blur_amt), bl, min(1, blur_amt), 0)
        dim = 0.12 * (self.level >= 3) + 0.33 * acc
        if t > self.speech_end:                     # финальный CTA-экран: фон уходит в тень
            dim = max(dim, 0.45 * C.clamp((t - self.speech_end) / 0.4, 0, 1))
        g = self._head_grad()                         # затемнение фона в зоне заголовка (читаемость за головой)
        bg = (bg.astype(np.float32) * ((1 - dim) * (1 - g))[:, None, None]).astype(np.uint8)
        self._person = person
        sf = [fcx + (v - fcx) * sp if j % 2 == 0 else fcy + (v - fcy) * sp for j, v in enumerate(f)]
        return np.ascontiguousarray(bg), a, sf

    def _head_grad(self):
        if getattr(self, "_hg", None) is None:
            y = np.arange(C.H, dtype=np.float32)
            top, y0, y1, y2 = 0.22, C.SAFE_T, C.HEAD_Y1 + 200, C.HEAD_Y1 + 420
            g = np.where(y < y0, top + (0.42 - top) * y / y0, 0.42)
            g = np.where(y > y1, 0.42 * np.clip(1 - (y - y1) / (y2 - y1), 0, 1), g)
            self._hg = g.astype(np.float32)
        return self._hg

    def composite(self, fr, a, t, d, k):
        """человек поверх фона и «задних» элементов; обводка и мягкое свечение силуэта"""
        cv2 = self.cv2
        if a is None or self._person is None:
            return
        A = a[:, :, None]
        out = fr.astype(np.float32) * (1 - A) + self._person.astype(np.float32) * A
        acc = self.accent(t, d)
        if self.level >= 4:
            sm = cv2.resize(a, (C.W // 4, C.H // 4))
            dil = cv2.dilate(sm, np.ones((3, 3), np.uint8), iterations=2)
            edge = np.clip(dil - sm, 0, 1)
            glow = cv2.GaussianBlur(edge, (0, 0), 3) * (0.55 + 0.45 * acc)
            glow = cv2.resize(glow, (C.W, C.H))[:, :, None] * (1 - A)
            col = np.array(C.hex_rgb(self.st["accent"]), np.float32)
            out = out + glow * col * 0.9
        fr[:] = np.clip(out, 0, 255).astype(np.uint8)
