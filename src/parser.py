import os
import re
import platform
import shutil
from typing import List, Optional, Tuple
from pypdf import PdfReader

class AudioRepository:
    def __init__(self, search_dir: str):
        self.search_dir = search_dir

    def _get_numeric_prefix(self, filename: str) -> int:
        match = re.match(r'^(\d+)\s*-\s*', filename)
        if match: 
            return int(match.group(1))
        return float('inf')

    def get_sorted_audio_files(self) -> List[str]:
        if not os.path.exists(self.search_dir):
            raise FileNotFoundError(f"Directory not found: {self.search_dir}")
            
        files = []
        for f in os.listdir(self.search_dir):
            if f.lower().endswith('.mp3'):
                if self._get_numeric_prefix(f) != float('inf'):
                    files.append(f)
                    
        return sorted(files, key=self._get_numeric_prefix)


class AnkiMediaSyncer:
    def __init__(self, profile_name: str = "User 1", log_callback=print):
        self.profile_name = profile_name
        self.log_callback = log_callback

    def resolve_media_dir(self) -> str:
        os_type = platform.system()
        
        if os_type == "Windows":
            base_dir = os.path.expandvars(r"%APPDATA%\Anki2")
        elif os_type == "Linux":
            native_path = os.path.expanduser("~/.local/share/Anki2")
            flatpak_path = os.path.expanduser("~/.var/app/net.ankiweb.Anki/.local/share/Anki2")
            base_dir = flatpak_path if not os.path.exists(native_path) and os.path.exists(flatpak_path) else native_path
        elif os_type == "Darwin":
            base_dir = os.path.expanduser("~/Library/Application Support/Anki2")
        else:
            return ""

        return os.path.join(base_dir, self.profile_name, "collection.media")

    def sync_audio_assets(self, source_dir: str, file_list: List[str]) -> bool:
        try:
            target_dir = self.resolve_media_dir()
            
            if not target_dir or not os.path.exists(target_dir):
                self.log_callback("[Warning] Anki collection.media directory could not be located automatically.")
                return False
                
            copied_count = 0
            for filename in file_list:
                source_path = os.path.join(source_dir, filename)
                target_path = os.path.join(target_dir, filename)
                
                shutil.copy2(source_path, target_path)
                copied_count += 1
                    
            self.log_callback(f"🎵 [Audio] Synced {copied_count} sound files directly into Anki.")
            return True
        except Exception as e:
            self.log_callback(f"[Warning] Failed to sync media assets: {e}")
            return False


class TextParser:
    _IRREGULAR_VERBS = {
        "be": ["be", "am", "is", "are", "was", "were", "been", "being"],
        "break": ["break", "broke", "broken", "breaking", "breaks"],
        "bring": ["bring", "brought", "bringing", "brings"],
        "build": ["build", "built", "building", "builds"],
        "buy": ["buy", "bought", "buying", "buys"],
        "call": ["call", "called", "calling", "calls"],
        "carry": ["carry", "carried", "carrying", "carries"],
        "catch": ["catch", "caught", "catching", "catches"],
        "come": ["come", "came", "coming", "comes"],
        "cut": ["cut", "cutting", "cuts"],
        "do": ["do", "did", "done", "doing", "does"],
        "drink": ["drink", "drank", "drunk", "drinking", "drinks"],
        "drive": ["drive", "drove", "driven", "driving", "drives"],
        "eat": ["eat", "ate", "eaten", "eating", "eats"],
        "fall": ["fall", "fell", "fallen", "falling", "falls"],
        "feel": ["feel", "felt", "feeling", "feels"],
        "find": ["find", "found", "finding", "finds"],
        "get": ["get", "got", "gotten", "getting", "gets"],
        "give": ["give", "gave", "given", "giving", "gives"],
        "go": ["go", "went", "gone", "going", "goes"],
        "grow": ["grow", "grew", "grown", "growing", "grows"],
        "have": ["have", "had", "having", "has"],
        "hear": ["hear", "heard", "hearing", "hears"],
        "hold": ["hold", "held", "holding", "holds"],
        "keep": ["keep", "kept", "keeping", "keeps"],
        "know": ["know", "knew", "known", "knowing", "knows"],
        "lay": ["lay", "laid", "laying", "lays"],
        "lead": ["lead", "led", "leading", "leads"],
        "leave": ["leave", "left", "leaving", "leaves"],
        "let": ["let", "letting", "lets"],
        "look": ["look", "looked", "looking", "looks"],
        "lose": ["lose", "lost", "losing", "loses"],
        "make": ["make", "made", "making", "makes"],
        "meet": ["meet", "met", "meeting", "meets"],
        "pay": ["pay", "paid", "paying", "pays"],
        "put": ["put", "putting", "puts"],
        "read": ["read", "reading", "reads"],
        "rise": ["rise", "rose", "risen", "rising", "rises"],
        "run": ["run", "ran", "running", "runs"],
        "say": ["say", "said", "saying", "says"],
        "see": ["see", "saw", "seen", "seeing", "sees"],
        "sell": ["sell", "sold", "selling", "sells"],
        "send": ["send", "sent", "sending", "sends"],
        "set": ["set", "setting", "sets"],
        "shake": ["shake", "shook", "shaken", "shaking", "shakes"],
        "show": ["show", "showed", "shown", "showing", "shows"],
        "sit": ["sit", "sat", "sitting", "sits"],
        "sleep": ["sleep", "slept", "sleeping", "sleeps"],
        "speak": ["speak", "spoke", "spoken", "speaking", "speaks"],
        "spend": ["spend", "spent", "spending", "spends"],
        "stand": ["stand", "stood", "standing", "stands"],
        "stick": ["stick", "stuck", "sticking", "sticks"],
        "strike": ["strike", "struck", "striking", "strikes"],
        "take": ["take", "took", "taken", "taking", "takes"],
        "tear": ["tear", "tore", "torn", "tearing", "tears"],
        "tell": ["tell", "told", "telling", "tells"],
        "think": ["think", "thought", "thinking", "thinks"],
        "throw": ["throw", "threw", "thrown", "throwing", "throws"],
        "turn": ["turn", "turned", "turning", "turns"],
        "wake": ["wake", "woke", "woken", "waking", "wakes"],
        "wear": ["wear", "wore", "worn", "wearing", "wears"],
        "win": ["win", "won", "winning", "wins"],
        "work": ["work", "worked", "working", "works"],
        "write": ["write", "wrote", "written", "writing", "writes"],
    }

    _CVC_DOUBLE_VERBS = {
        "chat", "drop", "fit", "grab", "nod", "plan", "rip", "rub",
        "slip", "step", "stop", "tip", "trip", "wrap",
    }

    _TRAILING_PREPS = {"for", "to", "of", "with", "about", "on", "in", "at", "from"}

    _NON_PLURAL_S_WORDS = {
        "as", "is", "us", "this", "his", "its", "was", "has", "does", "goes", "yes",
    }

    _ABBREV_PATTERN = re.compile(
        r'\b(?:Mr|Mrs|Ms|Dr|Prof|Sr|Jr|St|vs|etc|e\.g|i\.e|a\.m|p\.m|U\.S|U\.K)\.',
        flags=re.IGNORECASE,
    )

    def __init__(self, search_dir: str, log_callback=print):
        self.search_dir = search_dir
        self.log_callback = log_callback

    def _is_english_sentence(self, text: str) -> bool:
        cleaned = text.strip().replace("’", "'")
        if not cleaned or cleaned.startswith('---'):
            return False

        lower = cleaned.lower()
        words = set(re.findall(r"\b[a-zà-ÿ']+\b", lower))
        if not words:
            return False

        english_anchors = {
            'the', 'an', 'it', 'i', 'you', 'he', 'she', 'we', 'they', 'is', 'was', 'were',
            'be', 'been', 'being', 'will', 'wont', 'must', 'might', 'may',
            'can', 'cant', 'could', 'would', 'should', 'have', 'has', 'had', 'for',
            'to', 'of', 'in', 'on', 'at', 'with', 'without', 'this', 'that', 'these', 'those',
            'my', 'your', 'his', 'her', 'their', 'our', 'them', 'him', 'its',
            'always', 'never', 'but', 'and', 'any', 'some', 'all', 'dont', 'doesnt', 'didnt',
            'not', 'are', 'am', 'go', 'went', 'going', 'up', 'down', 'out', 'off', 'over',
            'under', 'into', 'onto', 'through', 'around', 'away', 'between', 'against',
            'before', 'after', 'while', 'because', 'which', 'than', 'then', 'until', 'since',
            'again', 'now', 'here', 'there', 'who', 'what', 'where', 'when', 'why', 'how',
            'did', 'does', 'make', 'made', 'get', 'got', 'take', 'took', 'come', 'came',
            'say', 'said', 'know', 'knew', 'think', 'thought', 'see', 'saw', 'look',
            'want', 'give', 'gave', 'use', 'find', 'tell', 'ask', 'work', 'seem',
            'feel', 'try', 'leave', 'call', 'drink', 'drank', 'keep', 'kept', 'run', 'ran',
            'put', 'break', 'broke', 'cope', 'coped', 'need', 'needs', 'needed', 'stop', 'wait',
            'okay', 'yes', 'let', 'lets', 'dear', 'kid', 'boy', 'girl', 'time', 'home', 'back',
            'just', 'only', 'much', 'many', 'very', 'too', 'also', 'well', 'way', 'still',
            'already', 'enough', 'please', 'everyone', 'someone', 'anyone', 'nobody',
            'nothing', 'everything', 'something', 'anything',
            'even', 'new', 'good', 'bad', 'great', 'right', 'really', 'us', 'ill', 'turn',
            'once', 'more', 'if', 'by', 'about', 'from',
        }

        portuguese_anchors = {
            'o', 'os', 'de', 'da', 'dos', 'das', 'na', 'nas',
            'um', 'uma', 'uns', 'umas', 'com', 'para', 'por', 'mais',
            'não', 'nao', 'mas', 'ele', 'ela', 'você', 'voce', 'nós', 'eles',
            'elas', 'ao', 'aos', 'que', 'como', 'foi', 'fomos', 'são',
            'sao', 'é', 'ou', 'já', 'ja', 'bem', 'muito', 'esta', 'está', 'estava',
            'pelo', 'pela', 'pelos', 'pelas', 'num', 'numa', 'eu', 'tu', 'meu',
            'minha', 'meus', 'minhas', 'teu', 'tua', 'seu', 'sua', 'seus', 'suas',
            'nosso', 'nossa', 'este', 'esse', 'essa', 'isso', 'isto', 'aquilo',
            'aquele', 'aquela', 'qual', 'quais', 'quem', 'tudo', 'nada', 'algo',
            'alguém', 'alguem', 'nenhum', 'nenhuma', 'cada', 'qualquer', 'ser',
            'estar', 'ter', 'haver', 'fazer', 'ir', 'poder', 'dizer', 'saber', 'querer',
            'ficar', 'ver', 'dar', 'achar', 'passar', 'dever', 'chegar', 'falar',
            'deixar', 'encontrar', 'levar', 'começar', 'partir', 'parecer', 'olhar',
            'aqui', 'ali', 'lá', 'cá', 'hoje', 'ontem', 'amanhã', 'agora', 'depois',
            'antes', 'sempre', 'nunca', 'quase', 'talvez', 'sim', 'certeza', 'vez',
            'significando', 'copo', 'veja',
        }

        english_score = len(words.intersection(english_anchors))
        portuguese_score = len(words.intersection(portuguese_anchors))

        if re.search(r'[ãõçáéíóúâêôà]', lower):
            portuguese_score += 2
        if re.search(r"\b[a-z]+(?:'t|'re|'ve|'ll|'d|'m|'s)\b", lower):
            english_score += 2

        return english_score > 0 and english_score > portuguese_score

    def _verb_forms(self, verb: str) -> List[str]:
        v = verb.lower()
        if v in self._IRREGULAR_VERBS:
            return self._IRREGULAR_VERBS[v]

        forms = [v]
        if v.endswith("e") and len(v) > 2:
            forms.extend([v + "d", v[:-1] + "ing", v + "s"])
        elif len(v) > 2 and v.endswith("y") and v[-2] not in "aeiou":
            forms.extend([v[:-1] + "ied", v + "ing", v[:-1] + "ies"])
        elif v.endswith(("s", "x", "z", "ch", "sh", "o")):
            forms.extend([v + "ed", v + "ing", v + "es"])
        else:
            forms.extend([v + "ed", v + "ing", v + "s"])
            if v in self._CVC_DOUBLE_VERBS:
                forms.extend([v + v[-1] + "ed", v + v[-1] + "ing"])

        return list(dict.fromkeys(forms))

    def _build_inflected_pattern(self, phrase: str) -> Optional[str]:
        if " " not in phrase:
            return None
        verb_base, rest = phrase.split(maxsplit=1)
        verb_pattern = "|".join(re.escape(f) for f in self._verb_forms(verb_base))

        rest_words = rest.split()
        rest_parts = []
        for idx, word in enumerate(rest_words):
            low = word.lower()
            if idx == len(rest_words) - 1 and low.endswith("s") and len(low) > 3 and low not in self._NON_PLURAL_S_WORDS:
                stem = re.escape(word[:-1])
                rest_parts.append(rf"(?:(?:a|an|the|my|your|his|her|their|our|some)\s+)?{stem}s?")
            else:
                rest_parts.append(re.escape(word))
        rest_pattern = r"\s+".join(rest_parts)

        return rf"\b(?:{verb_pattern})\b[^.!?;,]{{0,30}}\b{rest_pattern}\b"

    def _apply_en_formatting(self, text: str, pv_name: str) -> str:
        if not pv_name or "<u><b>" in text:
            return text

        candidates = [pv_name.strip()]
        words = pv_name.strip().split()
        if len(words) >= 3 and words[-1].lower() in self._TRAILING_PREPS:
            candidates.append(" ".join(words[:-1]))

        for candidate in candidates:
            safe_pv = re.escape(candidate).replace(r'\ ', r'\s+')
            direct_pattern = rf"\b({safe_pv})\b"
            if re.search(direct_pattern, text, flags=re.IGNORECASE):
                return re.sub(direct_pattern, r'<u><b>\g<0></b></u>', text, flags=re.IGNORECASE)

        for candidate in candidates:
            inflected_pattern = self._build_inflected_pattern(candidate)
            if inflected_pattern and re.search(inflected_pattern, text, flags=re.IGNORECASE):
                return re.sub(inflected_pattern, r'<u><b>\g<0></b></u>', text, flags=re.IGNORECASE)

        return text

    def _apply_pt_formatting(self, text: str, pv_name: str) -> str:
        return text

    def _is_footer_line(self, text: str) -> bool:
        low = text.lower()
        return any(
            marker in low
            for marker in (
                "bons estudos",
                "conheça mais do nosso trabalho",
                "nosso site:",
                "aprenda inglês de forma diferente",
                "mairovergara.com",
            )
        )

    def _font_style_flags(self, font_dict, cache: dict) -> Tuple[bool, bool]:
        if not font_dict:
            return (False, False)
        key = id(font_dict)
        if key in cache:
            return cache[key]

        is_bold = False
        is_italic = False
        try:
            basefont = str(font_dict.get('/BaseFont', '')).lower()
            if any(k in basefont for k in ('bold', 'black', 'demi', 'heavy', 'semibold')):
                is_bold = True
            if any(k in basefont for k in ('italic', 'oblique', 'slant')):
                is_italic = True

            descriptor = font_dict.get('/FontDescriptor')
            if descriptor is None and '/DescendantFonts' in font_dict:
                descendants = font_dict.get('/DescendantFonts')
                if descendants:
                    first_desc = descendants[0]
                    if hasattr(first_desc, 'get_object'):
                        first_desc = first_desc.get_object()
                    descriptor = first_desc.get('/FontDescriptor')
            if descriptor is not None:
                if hasattr(descriptor, 'get_object'):
                    descriptor = descriptor.get_object()
                weight = descriptor.get('/FontWeight')
                if weight is not None and float(weight) >= 600:
                    is_bold = True
                italic_angle = descriptor.get('/ItalicAngle')
                if italic_angle is not None and abs(float(italic_angle)) >= 1:
                    is_italic = True
                flags = descriptor.get('/Flags')
                if flags is not None:
                    flags_int = int(flags)
                    if flags_int & (1 << 6):
                        is_italic = True
                    if flags_int & (1 << 18):
                        is_bold = True
        except Exception:
            pass

        cache[key] = (is_bold, is_italic)
        return cache[key]

    def _extract_pdf_pairs(self, file_path: str, active_target_fallback: str) -> Optional[List[Tuple[str, str]]]:
        reader = PdfReader(file_path)
        font_cache = {}
        all_lines = []

        def xform(cm, x: float, y: float) -> Tuple[float, float]:
            return (cm[0] * x + cm[2] * y + cm[4], cm[1] * x + cm[3] * y + cm[5])

        for page in reader.pages:
            state = {'tr': 0, 'color': (0.0, 0.0, 0.0)}
            stack = []
            pts = []
            underlines = []
            runs = []

            def on_op(op, args, cm, tm):
                nonlocal state, pts
                if op == b'q':
                    stack.append(dict(state))
                elif op == b'Q':
                    if stack:
                        state = stack.pop()
                elif op == b'Tr' and args:
                    try:
                        state['tr'] = int(args[0])
                    except (ValueError, TypeError):
                        pass
                elif op in (b'sc', b'scn', b'rg') and len(args) >= 3:
                    try:
                        state['color'] = (float(args[0]), float(args[1]), float(args[2]))
                    except (ValueError, TypeError):
                        pass
                elif op == b'g' and args:
                    try:
                        v = float(args[0])
                        state['color'] = (v, v, v)
                    except (ValueError, TypeError):
                        pass
                elif op == b'k' and len(args) >= 4:
                    try:
                        c, m, y_c, k = float(args[0]), float(args[1]), float(args[2]), float(args[3])
                        state['color'] = ((1.0 - c) * (1.0 - k), (1.0 - m) * (1.0 - k), (1.0 - y_c) * (1.0 - k))
                    except (ValueError, TypeError):
                        pass
                elif op == b'm' and len(args) >= 2:
                    try:
                        pts = [xform(cm, float(args[0]), float(args[1]))]
                    except (ValueError, TypeError):
                        pts = []
                elif op == b'l' and len(args) >= 2:
                    try:
                        pts.append(xform(cm, float(args[0]), float(args[1])))
                    except (ValueError, TypeError):
                        pass
                elif op == b're' and len(args) >= 4:
                    try:
                        rx, ry, rw, rh = float(args[0]), float(args[1]), float(args[2]), float(args[3])
                        pts = [
                            xform(cm, rx, ry),
                            xform(cm, rx + rw, ry),
                            xform(cm, rx + rw, ry + rh),
                            xform(cm, rx, ry + rh),
                        ]
                    except (ValueError, TypeError):
                        pts = []
                elif op in (b'f', b'f*', b'S', b's', b'B', b'b'):
                    if len(pts) >= 2:
                        xs = [p[0] for p in pts]
                        ys = [p[1] for p in pts]
                        w = max(xs) - min(xs)
                        h = max(ys) - min(ys)
                        if 4.0 <= w <= 350.0 and h <= 3.0:
                            cr, cg, cb = state['color']
                            is_blue = (cb - max(cr, cg)) > 0.25
                            underlines.append((min(xs), max(xs), (min(ys) + max(ys)) / 2.0, is_blue))
                    pts = []
                elif op == b'n':
                    pts = []

            def on_text(text, cm, tm, font_dict, font_size):
                if not text or text == '\n':
                    return
                x, y = xform(cm, tm[4], tm[5])
                size = abs(cm[3] * tm[3] * (font_size or 1.0))
                if size <= 0:
                    size = abs(cm[0] * tm[0] * (font_size or 1.0)) or 12.0
                font_bold, font_italic = self._font_style_flags(font_dict, font_cache)
                bold = (state['tr'] == 2) or font_bold
                italic = (abs(tm[2]) > 0.01 * max(abs(tm[0]), abs(tm[3]), 1.0)) or font_italic
                cr, cg, cb = state['color']
                is_blue = (cb - max(cr, cg)) > 0.25
                runs.append({
                    'text': text,
                    'x': x,
                    'y': y,
                    'size': size,
                    'bold': bold,
                    'italic': italic,
                    'is_blue': is_blue,
                })

            page.extract_text(visitor_operand_before=on_op, visitor_text=on_text)

            for i, run in enumerate(runs):
                x0, y, sz = run['x'], run['y'], run['size']
                x1 = x0 + max(len(run['text']) * sz * 0.48, 2.0)
                if (
                    i + 1 < len(runs)
                    and abs(runs[i + 1]['y'] - y) < sz * 0.4
                    and 0 < (runs[i + 1]['x'] - x0) < len(run['text']) * sz * 1.2 + 12.0
                ):
                    x1 = runs[i + 1]['x']
                run['x1'] = x1
                run['underlined'] = False
                if not run['is_blue'] and re.search(r'[A-Za-zÀ-ÿ0-9]', run['text']):
                    rw = max(x1 - x0, 1.0)
                    for ux0, ux1, uy, u_blue in underlines:
                        if u_blue:
                            continue
                        if -0.5 <= (y - uy) <= sz * 0.45:
                            ov = min(x1, ux1) - max(x0, ux0)
                            if ov > 0 and ov >= 0.5 * rw:
                                run['underlined'] = True
                                break

            lines = []
            for run in runs:
                if (
                    not lines
                    or abs(run['y'] - lines[-1]['y']) > run['size'] * 0.45
                    or run['x'] < lines[-1]['x'] - 5.0
                    or (run['x'] - lines[-1]['last_x1']) > 80.0
                ):
                    lines.append({'y': run['y'], 'x': run['x'], 'last_x1': run['x1'], 'runs': [run]})
                else:
                    lines[-1]['runs'].append(run)
                    lines[-1]['last_x1'] = max(lines[-1]['last_x1'], run['x1'])

            for ln in lines:
                non_ws = [rn for rn in ln['runs'] if rn['text'].strip()]
                if not non_ws:
                    continue
                tot = sum(len(rn['text'].strip()) for rn in non_ws)
                bold_ratio = sum(len(rn['text'].strip()) for rn in non_ws if rn['bold']) / tot
                italic_ratio = sum(len(rn['text'].strip()) for rn in non_ws if rn['italic']) / tot
                plain = re.sub(r'\s+', ' ', "".join(rn['text'] for rn in ln['runs'])).strip()

                parts = []
                for rn in ln['runs']:
                    t = rn['text']
                    if rn['underlined']:
                        m = re.match(r'^(\s*)(.*?)(\s*)$', t, flags=re.DOTALL)
                        parts.append(f"{m.group(1)}<u><b>{m.group(2)}</b></u>{m.group(3)}")
                    else:
                        parts.append(t)
                formatted = re.sub(r'\s+', ' ', "".join(parts)).strip()
                formatted = re.sub(r'</b></u>(\s*)<u><b>', r'\1', formatted)

                all_lines.append({
                    'plain': plain,
                    'formatted': formatted,
                    'bold_ratio': bold_ratio,
                    'italic_ratio': italic_ratio,
                    'has_blue_link': any(rn['is_blue'] for rn in non_ws),
                })

        en_styled = sum(
            1 for ln in all_lines
            if ln['bold_ratio'] >= 0.7 and ln['italic_ratio'] >= 0.6 and not self._is_footer_line(ln['plain'])
        )
        pt_styled = sum(
            1 for ln in all_lines
            if ln['bold_ratio'] < 0.5 and ln['italic_ratio'] >= 0.6 and not self._is_footer_line(ln['plain'])
        )
        if en_styled < 1 or pt_styled < 1:
            return None

        active_target = active_target_fallback
        for ln in all_lines:
            if ln['italic_ratio'] < 0.6:
                target_match = re.search(
                    r"(?:Phrasal [Vv]erb|Estruturas do ingl[êe]s|Express[ãa]o):\s*([A-ZÀ-Ý0-9\s'\-]+)",
                    ln['plain'],
                )
                if target_match:
                    active_target = target_match.group(1).strip()
                    break

        pairs = []
        current_en = []
        current_pt = []

        def flush():
            nonlocal current_en, current_pt
            if current_en and current_pt:
                en_str = re.sub(r'</b></u>(\s*)<u><b>', r'\1', " ".join(current_en)).strip()
                pt_str = re.sub(r'</b></u>(\s*)<u><b>', r'\1', " ".join(current_pt)).strip()
                if "<u><b>" not in en_str:
                    en_str = self._apply_en_formatting(en_str, active_target)
                pairs.append((en_str, pt_str))
            current_en = []
            current_pt = []

        idx = 0
        while idx < len(all_lines):
            ln = all_lines[idx]
            if not ln['plain']:
                idx += 1
                continue
            if self._is_footer_line(ln['plain']):
                flush()
                break
            if ln['italic_ratio'] < 0.6:
                flush()
                idx += 1
                continue
            if ln['bold_ratio'] >= 0.7:
                if current_pt:
                    flush()
                current_en.append(ln['formatted'])
                idx += 1
            elif ln['bold_ratio'] < 0.5:
                if ln['plain'].startswith('('):
                    group = [ln]
                    j = idx
                    while (
                        ')' not in group[-1]['plain']
                        and j + 1 < len(all_lines)
                        and all_lines[j + 1]['italic_ratio'] >= 0.6
                        and all_lines[j + 1]['bold_ratio'] < 0.5
                    ):
                        j += 1
                        group.append(all_lines[j])
                    group_text = " ".join(g['plain'] for g in group)
                    if any(g['has_blue_link'] for g in group) or re.match(
                        r'^\(\s*(?:leia|veja|confira|clique|saiba\s+mais|acesse|nota\s*:|obs\.?\s*:)',
                        group_text,
                        flags=re.IGNORECASE,
                    ):
                        idx = j + 1
                        continue
                if current_en:
                    current_pt.append(ln['formatted'])
                idx += 1
            else:
                idx += 1

        flush()
        return pairs

    def _extract_section_target(self, chunk: str) -> str:
        heading_match = re.match(
            r'^\d+\s*[•\*\-–—]?\s*(?:Comecemos com|Começamos com|Agora é a vez de|Agora e a vez de|Now it(?:\'s)? time for|Time for|Let\'s start with)\s+(.+?):$',
            chunk,
            flags=re.IGNORECASE,
        )
        if heading_match:
            return heading_match.group(1).strip()
        return ""

    def _extract_plain_text_pairs(self, full_text: str, fallback_name: str) -> List[Tuple[str, str]]:
        pairs = []
        active_target = fallback_name
        target_match = re.search(r'(?:Phrasal [Vv]erb|Estruturas do ingl[êe]s):\s*([A-Z\s\']+)', full_text)
        if target_match:
            active_target = target_match.group(1).strip()

        footer_match = re.search(r'(?i)(bons estudos|conheça mais do nosso trabalho|nosso site:)', full_text)
        if footer_match:
            full_text = full_text[:footer_match.start()]

        if active_target:
            pattern = rf'(?i)(phrasal verb|expressão|estruturas do inglês)[\s:\-]*{re.escape(active_target)}'
            full_text = re.sub(pattern, '', full_text)

        full_text = re.sub(r'(?i)^(phrasal verb|expressão|estruturas do inglês).*$', '', full_text, flags=re.MULTILINE)
        full_text = re.sub(r'(www\.[^\s]+|https?://[^\s]+)', '', full_text)
        full_text = re.sub(
            r'\(\s*(?:leia|veja|confira|clique|saiba\s+mais|acesse)[^)]*\)',
            ' ',
            full_text,
            flags=re.IGNORECASE,
        )

        # Protect common abbreviations from sentence splitting
        protected_text = self._ABBREV_PATTERN.sub(lambda m: m.group(0).replace('.', '<DOT>'), full_text)
        # Split heading colons (at line end or after numbered heading intros) without splitting mid-sentence colons
        protected_text = re.sub(r':\s*(?:\n|$)', ':<SPLIT>', protected_text)
        sanitized_text = re.sub(r'([.!?][)"’]?)([A-Za-zÀ-ÿ(])', r'\1 \2', protected_text)
        normalized_text = re.sub(r'\s+', ' ', sanitized_text)
        split_text = re.sub(r'([.!?][)"’]?)\s+', r'\1<SPLIT>', normalized_text)
        chunks = [c.replace('<DOT>', '.').strip() for c in split_text.split('<SPLIT>') if c.strip()]

        current_en = []
        current_pt = []

        def flush():
            nonlocal current_en, current_pt
            if current_en and current_pt:
                english_txt = self._apply_en_formatting(" ".join(current_en), active_target)
                portuguese_txt = self._apply_pt_formatting(" ".join(current_pt), active_target)
                pairs.append((english_txt, portuguese_txt))
            current_en = []
            current_pt = []

        for chunk in chunks:
            chunk = chunk.strip()
            heading_target = self._extract_section_target(chunk)
            if heading_target:
                flush()
                active_target = heading_target
                continue

            num_prefix_match = re.match(r'^\d+\s*[-–—•*]\s+(.+)$', chunk)
            if num_prefix_match:
                stripped_body = num_prefix_match.group(1).strip()
                if not self._is_english_sentence(stripped_body):
                    flush()
                    continue
                chunk = stripped_body
            else:
                chunk = re.sub(r'^\d+\s*[-–—.)]\s*', '', chunk).strip()

            if not re.search(r'[a-zA-ZÀ-ÿ]', chunk):
                continue

            low = chunk.lower()
            is_noise = (
                "mairovergara" in low
                or "conheça mais" in low
                or "leia o post" in low
                or "nosso site" in low
                or "aprenda inglês de forma diferente" in low
                or "bons estudos" in low
                or (chunk.startswith('(') and chunk.endswith(')'))
            )

            if is_noise:
                continue

            if self._is_english_sentence(chunk):
                if current_pt:
                    flush()
                current_en.append(chunk)
            else:
                if current_en:
                    current_pt.append(chunk)

        flush()
        return pairs

    def extract_pairs(self) -> List[Tuple[str, str]]:
        if not os.path.exists(self.search_dir):
            raise FileNotFoundError(f"Directory not found: {self.search_dir}")

        pairs = []
        files = [f for f in os.listdir(self.search_dir) if f.lower().endswith(('.txt', '.pdf'))]

        for filename in sorted(files):
            fallback_name = os.path.splitext(filename)[0].split(" - ")[0].strip()
            file_path = os.path.join(self.search_dir, filename)

            if filename.lower().endswith('.pdf'):
                self.log_callback(f"📄 [Processing] Analyzing source document: {filename}")
                styled_pairs = self._extract_pdf_pairs(file_path, fallback_name)
                if styled_pairs is not None:
                    pairs.extend(styled_pairs)
                    continue

                reader = PdfReader(file_path)
                full_text = ""
                for page in reader.pages:
                    page_text = page.extract_text()
                    if page_text:
                        full_text += " " + page_text
                pairs.extend(self._extract_plain_text_pairs(full_text, fallback_name))
            else:
                with open(file_path, 'r', encoding='utf-8') as f:
                    full_text = f.read()
                pairs.extend(self._extract_plain_text_pairs(full_text, fallback_name))

        return pairs


class AnkiPackageGenerator:
    def __init__(self, audio_repo: AudioRepository, text_parser: TextParser, log_callback=print):
        self.audio_repo = audio_repo
        self.text_parser = text_parser
        self.log_callback = log_callback

    @staticmethod
    def _normalize_words(text: str) -> List[str]:
        plain = re.sub(r'<[^>]+>', '', text).replace("’", "'").lower()
        return [w.replace("'", "") for w in re.findall(r"[a-z0-9]+(?:'[a-z0-9]+)?", plain)]

    @classmethod
    def _audio_clue_words(cls, filename: str) -> List[str]:
        stem = os.path.splitext(filename)[0]
        stem = re.sub(r'^\d+\s*[-–—.]\s*', '', stem)
        return cls._normalize_words(stem)

    @classmethod
    def _prefix_match_score(cls, english_text: str, audio_filename: str) -> float:
        clue = cls._audio_clue_words(audio_filename)
        en_words = cls._normalize_words(english_text)
        if not clue or not en_words:
            return 0.0

        k = min(len(clue), len(en_words))
        pos_matches = sum(1 for a, b in zip(clue[:k], en_words[:k]) if a == b)
        pos_score = pos_matches / len(clue)

        # Monotonic subsequence check within the opening window
        window = en_words[:len(clue) + 2]
        wi = 0
        sub_matches = 0
        for cw in clue:
            while wi < len(window) and window[wi] != cw:
                wi += 1
            if wi < len(window):
                sub_matches += 1
                wi += 1
        sub_score = 0.85 * (sub_matches / len(clue))

        return max(pos_score, sub_score)

    def _align_pairs_and_audios(
        self,
        text_pairs: List[Tuple[str, str]],
        audio_files: List[str],
    ) -> List[Tuple[Tuple[str, str], str]]:
        if not text_pairs or not audio_files:
            return []

        n = len(text_pairs)
        m = len(audio_files)

        scores = [
            [self._prefix_match_score(text_pairs[i][0], audio_files[j]) for j in range(m)]
            for i in range(n)
        ]

        matched_audio_count = sum(
            1 for j in range(m) if max(scores[i][j] for i in range(n)) >= 0.6
        )

        # Generic audio filenames (e.g. "1 - track.mp3"): fall back to positional zip
        if matched_audio_count < (m / 2.0):
            if n != m:
                self.log_callback(
                    f"[Warning] Found {n} text cards and {m} audio files; aligning by position."
                )
            total = min(n, m)
            return [(text_pairs[idx], audio_files[idx]) for idx in range(total)]

        # Fast path when counts match and every positional pair verifies cleanly
        if n == m and all(scores[i][i] >= 0.6 for i in range(n)):
            return [(text_pairs[idx], audio_files[idx]) for idx in range(n)]

        # Monotonic DP alignment to prevent off-by-one shift cascades
        dp = [[0.0] * (m + 1) for _ in range(n + 1)]
        choice = [[0] * (m + 1) for _ in range(n + 1)]  # 1: match, 2: skip card, 3: skip audio

        for i in range(1, n + 1):
            for j in range(1, m + 1):
                best_val = dp[i - 1][j]
                best_ch = 2

                if dp[i][j - 1] > best_val:
                    best_val = dp[i][j - 1]
                    best_ch = 3

                sc = scores[i - 1][j - 1]
                if sc >= 0.5:
                    cand = dp[i - 1][j - 1] + (10.0 * sc) - (0.01 * abs((i - 1) - (j - 1)))
                    if cand > best_val:
                        best_val = cand
                        best_ch = 1

                dp[i][j] = best_val
                choice[i][j] = best_ch

        aligned = []
        i, j = n, m
        while i > 0 and j > 0:
            ch = choice[i][j]
            if ch == 1:
                aligned.append((text_pairs[i - 1], audio_files[j - 1]))
                i -= 1
                j -= 1
            elif ch == 2:
                i -= 1
            else:
                j -= 1
        aligned.reverse()

        skipped_cards = n - len(aligned)
        skipped_audios = m - len(aligned)
        if skipped_cards or skipped_audios:
            self.log_callback(
                f"[Warning] Audio/text mismatch: skipped {skipped_cards} unmatched card(s) and {skipped_audios} unmatched audio file(s)."
            )

        return aligned

    def generate_import_file(self, output_path: str) -> List[str]:
        audio_files = self.audio_repo.get_sorted_audio_files()
        text_pairs = self.text_parser.extract_pairs()

        if not text_pairs:
            return []

        aligned = self._align_pairs_and_audios(text_pairs, audio_files)
        used_audio_files = []

        with open(output_path, 'w', encoding='utf-8') as out_file:
            for (english, portuguese), audio_filename in aligned:
                front_field = f"{english}[sound:{audio_filename}]"
                back_field = portuguese
                out_file.write(f"{front_field}\t{back_field}\n")
                used_audio_files.append(audio_filename)

        self.log_callback(f"💾 [Saved] Anki import file compiled successfully at:\n   '{output_path}'")
        return used_audio_files


def execute_pipeline(inputs_dir: str, anki_profile: str = "User 1", log_callback=print, output_path: str = None) -> bool:
    try:
        if not os.path.exists(inputs_dir):
            log_callback(f"[Error] Selected directory does not exist: {inputs_dir}")
            return False

        audio_repo = AudioRepository(search_dir=inputs_dir)
        text_parser = TextParser(search_dir=inputs_dir, log_callback=log_callback)
        
        if not output_path:
            doc_files = [f for f in os.listdir(inputs_dir) if f.lower().endswith(('.txt', '.pdf'))]
            if not doc_files:
                log_callback("[Error] No valid .pdf or .txt source documents found in directory.")
                return False
            pv_name = os.path.splitext(doc_files[0])[0].split(" - ")[0].strip()
            parent_dir = os.path.dirname(os.path.abspath(inputs_dir))
            output_path = os.path.join(parent_dir, f"{pv_name}.txt")
        
        generator = AnkiPackageGenerator(audio_repo, text_parser, log_callback=log_callback)
        active_audios = generator.generate_import_file(output_path=output_path)
        
        if active_audios:
            syncer = AnkiMediaSyncer(profile_name=anki_profile, log_callback=log_callback)
            media_synced = syncer.sync_audio_assets(source_dir=inputs_dir, file_list=active_audios)
            if media_synced:
                log_callback(f"[Done] Created {len(active_audios)} cards from '{inputs_dir}' and synced audio into Anki profile '{anki_profile}'.")
            else:
                log_callback(f"[Done] Created {len(active_audios)} cards from '{inputs_dir}' and wrote the import file to '{output_path}', but audio sync could not be confirmed.")
        
        return True
    except Exception as e:
        log_callback(f"[Error] Critical pipeline failure: {e}")
        return False