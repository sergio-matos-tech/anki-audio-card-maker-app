import os
import random
import unittest
import tempfile
from unittest.mock import patch
from src.parser import AnkiMediaSyncer, AnkiPackageGenerator, AudioRepository, TextParser, execute_pipeline


def _build_minimal_pdf(stream_str: str) -> bytes:
    """Build a valid single-page PDF 1.4 byte payload from a content stream string."""
    stream_bytes = stream_str.encode("latin1")
    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n"
        ),
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>\nendobj\n",
        (
            f"5 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("latin1")
            + stream_bytes
            + b"\nendstream\nendobj\n"
        ),
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("latin1"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("latin1"))
    out.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin1")
    )
    return bytes(out)

class TestAnkiPipeline(unittest.TestCase):
    """Integration test suite to verify the stability of the decoupled parsing engine."""

    def setUp(self):
        # Create a dynamic temporary directory for isolated file manipulations
        self.test_dir = tempfile.TemporaryDirectory()
        self.inputs_path = os.path.join(self.test_dir.name, "inputs")
        os.makedirs(self.inputs_path)
        
        # In-memory log capture buffer to inspect emitted engine messages
        self.logs = []
        self.mock_logger = lambda message: self.logs.append(message)

    def tearDown(self):
        # Cleanly wipe the virtual workspace after execution
        self.test_dir.cleanup()

    def test_pipeline_fails_on_missing_directory(self):
        """Ensures the pipeline exits gracefully with False if the directory does not exist."""
        bad_path = os.path.join(self.inputs_path, "ghost_folder")
        result = execute_pipeline(inputs_dir=bad_path, anki_profile="User 1", log_callback=self.mock_logger)
        
        self.assertFalse(result)
        self.assertTrue(any("[Error]" in log for log in self.logs))

    def test_pipeline_fails_on_empty_directory(self):
        """Ensures the pipeline flags empty directories with explicit error messaging."""
        result = execute_pipeline(inputs_dir=self.inputs_path, anki_profile="User 1", log_callback=self.mock_logger)
        
        self.assertFalse(result)
        self.assertTrue(any("No valid .pdf or .txt source documents" in log for log in self.logs))

    def test_pipeline_executes_successfully_with_valid_mock_files(self):
        """Validates successful ingestion, parsing sequence, and mapping execution."""
        # Setup a valid filename matching our split structural requirements (PREFIX - Details)
        mock_doc_path = os.path.join(self.inputs_path, "TEST PV - Phrasal Verbs.txt")
        mock_audio_path = os.path.join(self.inputs_path, "1 - Test audio.mp3")
        
        # Populate dummy data
        with open(mock_doc_path, 'w', encoding='utf-8') as f:
            f.write("This is an English test statement. Esta é uma frase de teste em português.")
            
        with open(mock_audio_path, 'wb') as f:
            f.write(b"dummy audio binary data data")

        # Run pipeline targeting our isolated sandbox
        # Note: AnkiMediaSyncer will log a safe [Warning] if Anki isn't running or configured on this environment
        result = execute_pipeline(inputs_dir=self.inputs_path, anki_profile="User 1", log_callback=self.mock_logger)
        
        # Verify the pipeline engine successfully compiled the matching pairs
        self.assertTrue(result)
        
        # Verify that a custom mapped mapping export file was created in the parent folder
        expected_output_txt = os.path.join(self.test_dir.name, "TEST PV.txt")
        self.assertTrue(os.path.exists(expected_output_txt))


    def test_sync_audio_assets_overwrites_existing_media(self):
        source_dir = os.path.join(self.inputs_path, "inputs")
        os.makedirs(source_dir, exist_ok=True)

        filename = "1 - Test audio.mp3"
        source_path = os.path.join(source_dir, filename)
        with open(source_path, 'wb') as f:
            f.write(b"new dummy audio data")

        with tempfile.TemporaryDirectory() as media_dir:
            target_path = os.path.join(media_dir, filename)
            with open(target_path, 'wb') as f:
                f.write(b"old audio data")

            syncer = AnkiMediaSyncer(log_callback=self.mock_logger)
            with patch.object(AnkiMediaSyncer, "resolve_media_dir", return_value=media_dir):
                result = syncer.sync_audio_assets(source_dir=source_dir, file_list=[filename])

            self.assertTrue(result)
            with open(target_path, 'rb') as f:
                self.assertEqual(f.read(), b"new dummy audio data")

    def test_pipeline_logs_explicit_success_message(self):
        mock_doc_path = os.path.join(self.inputs_path, "TEST PV - Phrasal Verbs.txt")
        mock_audio_path = os.path.join(self.inputs_path, "1 - Test audio.mp3")
        with open(mock_doc_path, 'w', encoding='utf-8') as f:
            f.write("This is an English test statement. Esta é uma frase de teste em português.")
        with open(mock_audio_path, 'wb') as f:
            f.write(b"dummy audio binary data data")

        result = execute_pipeline(inputs_dir=self.inputs_path, anki_profile="User 1", log_callback=self.mock_logger)
        self.assertTrue(result)
        self.assertTrue(any("[Done] Created 1 cards" in log for log in self.logs))

    def test_expression_target_highlights_shorter_core_phrase(self):
        mock_doc_path = os.path.join(self.inputs_path, "Keep An Eye Out For.txt")
        mock_audio_path = os.path.join(self.inputs_path, "1 - Test audio.mp3")
        with open(mock_doc_path, 'w', encoding='utf-8') as f:
            f.write(
                "Keep an eye out for spyware programs that install themselves on your computer.\n"
                "Fique atento a programas espiões que instalam a si mesmos em seu computador.\n"
                "You and your friends keep an eye out — if there's any trouble we'll make a break for it.\n"
                "Vocês e seus amigos fiquem atentos — se houver qualquer problema nós fugiremos.\n"
            )
        with open(mock_audio_path, 'wb') as f:
            f.write(b"dummy audio")
        with open(os.path.join(self.inputs_path, "2 - Test audio.mp3"), 'wb') as f:
            f.write(b"dummy audio 2")

        result = execute_pipeline(inputs_dir=self.inputs_path, anki_profile="User 1", log_callback=self.mock_logger)
        self.assertTrue(result)

        output_path = os.path.join(self.test_dir.name, "Keep An Eye Out For.txt")
        self.assertTrue(os.path.exists(output_path))
        with open(output_path, 'r', encoding='utf-8') as f:
            content = f.read()
        self.assertIn('<u><b>keep an eye out for</b></u>', content.lower())
        self.assertIn('<u><b>keep an eye out</b></u>', content.lower())

    def test_run_errand_singular_forms_are_highlighted(self):
        mock_doc_path = os.path.join(self.inputs_path, "Run Errands.txt")
        mock_audio_path = os.path.join(self.inputs_path, "1 - Test audio.mp3")
        with open(mock_doc_path, 'w', encoding='utf-8') as f:
            f.write(
                "I'm just stepping out to run an errand. I'll be back soon.\n"
                "Eu vou dar uma saidinha para resolver uma coisa. Volto logo.\n"
            )
        with open(mock_audio_path, 'wb') as f:
            f.write(b"dummy audio")

        result = execute_pipeline(inputs_dir=self.inputs_path, anki_profile="User 1", log_callback=self.mock_logger)
        self.assertTrue(result)

        output_path = os.path.join(self.test_dir.name, "Run Errands.txt")
        self.assertTrue(os.path.exists(output_path))
        with open(output_path, 'r', encoding='utf-8') as f:
            content = f.read()
        self.assertIn('<u><b>run an errand</b></u>', content.lower())

    def test_random_large_expression_and_phrasal_verb_highlighting_with_audio_mapping(self):
        random.seed(42)
        targets = [
            "Look Up To",
            "Keep On",
            "Turn Around",
            "Put Through",
            "Work Out",
            "Drink Up",
            "Break Down",
            "Take Off",
            "Call Off",
            "Get Around To",
        ]

        card_count = len(targets)
        audio_files = []

        portuguese_variants = [
            "Eu vou fazer isso depois.",
            "Nós precisamos continuar com isso.",
            "Ela já se deu conta disso.",
            "Eles estão preocupados com a situação.",
            "Você pode resolver isso mais tarde.",
            "Ele acabou de falar sobre isso.",
            "Nós vamos encontrar uma solução.",
            "Ela não quer desistir agora.",
            "Nós já tratamos desse problema.",
            "Eles vão cuidar disso hoje.",
        ]

        for index, target in enumerate(targets, start=1):
            phrase_file = os.path.join(self.inputs_path, f"{target}.txt")
            verb_phrase = target.lower()
            sentence = (
                f"{random.choice(['I', 'We', 'They', 'She'])} {random.choice(['really', 'always', 'never', 'just'])} "
                f"{verb_phrase} {random.choice(['the problem', 'this issue', 'the situation', 'that decision'])} "
                f"before we leave."
            )
            translation = random.choice(portuguese_variants)
            with open(phrase_file, 'w', encoding='utf-8') as f:
                f.write(sentence + "\n")
                f.write(translation + "\n")
            audio_files.append(f"{index} - random audio.mp3")

        for audio_name in audio_files:
            with open(os.path.join(self.inputs_path, audio_name), 'wb') as f:
                f.write(b"audio payload for " + audio_name.encode('utf-8'))

        with tempfile.TemporaryDirectory() as media_dir:
            with patch.object(AnkiMediaSyncer, "resolve_media_dir", return_value=media_dir):
                result = execute_pipeline(inputs_dir=self.inputs_path, anki_profile="User 1", log_callback=self.mock_logger)

            self.assertTrue(result)
            self.assertTrue(any("Created " in log and "cards" in log for log in self.logs))

            tx_files = [f for f in os.listdir(self.test_dir.name) if f.lower().endswith('.txt')]
            self.assertEqual(len(tx_files), 1)
            output_path = os.path.join(self.test_dir.name, tx_files[0])
            self.assertTrue(os.path.exists(output_path))

            with open(output_path, 'r', encoding='utf-8') as f:
                output_lines = [line.strip() for line in f if line.strip()]

            self.assertEqual(len(output_lines), card_count)
            for idx, target in enumerate(targets, start=1):
                audio_name = f"{idx} - random audio.mp3"
                self.assertTrue(any(audio_name in line for line in output_lines), f"Missing audio mapping for {audio_name}")
            for line in output_lines:
                self.assertIn('<u><b>', line)
                self.assertIn('</b></u>', line)

            for audio_name in audio_files:
                target_path = os.path.join(media_dir, audio_name)
                self.assertTrue(os.path.exists(target_path), f"Audio file {audio_name} was not synced")
                with open(target_path, 'rb') as f:
                    self.assertIn(b"audio payload", f.read())

    def test_styled_pdf_extracts_underlines_and_filters_headings_and_notes(self):
        stream = "\n".join([
            "0 0 0 sc 2 Tr BT 15 0 0 15 72 720 Tm /F1 1 Tf (Phrasal Verb: COPE WITH) Tj ET",
            "0 0 0 sc 0 Tr BT 12 0 0 12 72 690 Tm /F1 1 Tf (1 - Lidar com algo.) Tj ET",
            "2 Tr",
            "BT 12 0 4 12 72 660 Tm /F1 1 Tf (She must ) Tj ET",
            "BT 12 0 4 12 132 660 Tm /F1 1 Tf (cope with) Tj ET",
            "BT 12 0 4 12 190 660 Tm /F1 1 Tf ( it.) Tj ET",
            "132 658 m 190 658 l 190 657 l 132 657 l h f",
            "0 Tr",
            "BT 12 0 4 12 72 644 Tm /F1 1 Tf (Ela precisa ) Tj ET",
            "BT 12 0 4 12 138 644 Tm /F1 1 Tf (lidar com) Tj ET",
            "BT 12 0 4 12 192 644 Tm /F1 1 Tf ( isso.) Tj ET",
            "138 642 m 192 642 l 192 641 l 138 641 l h f",
            "0 0 0 sc 0 Tr BT 12 0 0 12 72 620 Tm /F1 1 Tf (2 - Um segundo significado, mais proximo da raiz do verbo.) Tj ET",
            "2 Tr",
            "BT 12 0 4 12 72 596 Tm /F1 1 Tf (They ) Tj ET",
            "BT 12 0 4 12 106 596 Tm /F1 1 Tf (coped with) Tj ET",
            "BT 12 0 4 12 170 596 Tm /F1 1 Tf ( it.) Tj ET",
            "106 594 m 170 594 l 170 593 l 106 593 l h f",
            "0 Tr",
            "BT 12 0 4 12 72 580 Tm /F1 1 Tf (Eles ) Tj ET",
            "BT 12 0 4 12 102 580 Tm /F1 1 Tf (enfrentaram) Tj ET",
            "BT 12 0 4 12 174 580 Tm /F1 1 Tf ( isso.) Tj ET",
            "102 578 m 174 578 l 174 577 l 102 577 l h f",
            r"0 0 0 sc BT 12 0 4 12 72 564 Tm /F1 1 Tf (\(Leia aqui sobre ) Tj ET",
            "0.02 0.39 0.76 sc BT 12 0 4 12 168 564 Tm /F1 1 Tf (trouble) Tj ET",
            "0.02 0.39 0.76 sc 168 562 m 210 562 l 210 561 l 168 561 l h f",
            r"0 0 0 sc BT 12 0 4 12 210 564 Tm /F1 1 Tf (.\)) Tj ET",
            "0 0 0 sc 0 Tr BT 12 0 0 12 72 520 Tm /F1 1 Tf (Bons estudos) Tj ET",
        ])
        pdf_path = os.path.join(self.inputs_path, "COPE WITH - Phrasal Verbs.pdf")
        with open(pdf_path, "wb") as f:
            f.write(_build_minimal_pdf(stream))

        parser = TextParser(self.inputs_path, log_callback=self.mock_logger)
        pairs = parser.extract_pairs()

        self.assertEqual(len(pairs), 2)
        self.assertEqual(pairs[0], ("She must <u><b>cope with</b></u> it.", "Ela precisa <u><b>lidar com</b></u> isso."))
        self.assertEqual(pairs[1], ("They <u><b>coped with</b></u> it.", "Eles <u><b>enfrentaram</b></u> isso."))

    def test_real_drink_up_pdf_preserves_underlines_and_audio_alignment(self):
        repo_inputs = os.path.abspath("inputs")
        sample_pdf = os.path.join(repo_inputs, "DRINK UP - Phrasal Verbs - Mairo vergara.pdf")
        if not os.path.exists(sample_pdf):
            self.skipTest("Local sample inputs/DRINK UP PDF not present")

        parser = TextParser(repo_inputs, log_callback=self.mock_logger)
        repo = AudioRepository(repo_inputs)
        pairs = parser.extract_pairs()
        audios = repo.get_sorted_audio_files()

        self.assertEqual(len(pairs), 15)
        self.assertEqual(len(audios), 15)
        for en, pt in pairs:
            self.assertIn("<u><b>", en)
            self.assertIn("<u><b>", pt)
            self.assertNotIn("Comecemos com", pt)
            self.assertNotIn("Agora, veja", pt)
            self.assertNotIn("Leia o post", pt)
            self.assertNotIn("Bons estudos", pt)

        # Split phrasal verb in card 6
        self.assertEqual(pairs[5][0], "Who <u><b>drank</b></u> all the root beer <u><b>up</b></u>?")
        self.assertEqual(pairs[5][1], "Quem <u><b>bebeu toda</b></u> a cerveja sem álcool?")

        gen = AnkiPackageGenerator(repo, parser, log_callback=self.mock_logger)
        aligned = gen._align_pairs_and_audios(pairs, audios)
        self.assertEqual(len(aligned), 15)
        for idx, ((_, _), audio_name) in enumerate(aligned):
            self.assertEqual(audio_name, audios[idx])

    def test_plain_text_filters_numbered_portuguese_headings_and_handles_short_en_and_silent_e(self):
        doc_path = os.path.join(self.inputs_path, "COPE WITH - Phrasal Verbs.txt")
        with open(doc_path, "w", encoding="utf-8") as f:
            f.write(
                "1 - Lidar com algo.\n"
                "She bought a house. Ela comprou uma casa.\n"
                "2 - Um segundo significado, mais próximo da raiz do verbo, é o de “ter de enfrentar” ou “lutar com” alguma dificuldade.\n"
                "Give me a break! Me dá um tempo!\n"
                "3 - Finalmente, cope with pode significar “suportar” ou “aguentar” uma situação difícil.\n"
                "They coped with YouTube comments. Eles lidaram com a expressão no YouTube.\n"
            )

        parser = TextParser(self.inputs_path, log_callback=self.mock_logger)
        pairs = parser.extract_pairs()

        self.assertEqual(len(pairs), 3)
        self.assertEqual(pairs[0], ("She bought a house.", "Ela comprou uma casa."))
        self.assertEqual(pairs[1], ("Give me a break!", "Me dá um tempo!"))
        self.assertEqual(
            pairs[2],
            ("They <u><b>coped with</b></u> YouTube comments.", "Eles lidaram com a expressão no YouTube."),
        )

    def test_audio_alignment_handles_missing_middle_audio_without_shift_cascade(self):
        doc_path = os.path.join(self.inputs_path, "TEST.txt")
        with open(doc_path, "w", encoding="utf-8") as f:
            f.write(
                "First sentence is here. Primeira frase aqui.\n"
                "Second sentence is here. Segunda frase aqui.\n"
                "Third sentence is here. Terceira frase aqui.\n"
                "Fourth sentence is here. Quarta frase aqui.\n"
            )
        for name in ["1 - First sentence is.mp3", "2 - Second sentence is.mp3", "4 - Fourth sentence is.mp3"]:
            with open(os.path.join(self.inputs_path, name), "wb") as f:
                f.write(b"mp3")

        out_path = os.path.join(self.test_dir.name, "out.txt")
        gen = AnkiPackageGenerator(
            AudioRepository(self.inputs_path),
            TextParser(self.inputs_path, log_callback=self.mock_logger),
            log_callback=self.mock_logger,
        )
        used = gen.generate_import_file(out_path)
        self.assertEqual(used, ["1 - First sentence is.mp3", "2 - Second sentence is.mp3", "4 - Fourth sentence is.mp3"])
        self.assertTrue(any("[Warning]" in log for log in self.logs))

        with open(out_path, "r", encoding="utf-8") as f:
            lines = [line.strip() for line in f if line.strip()]
        self.assertEqual(len(lines), 3)
        self.assertIn("First sentence is here.[sound:1 - First sentence is.mp3]", lines[0])
        self.assertIn("Second sentence is here.[sound:2 - Second sentence is.mp3]", lines[1])
        self.assertIn("Fourth sentence is here.[sound:4 - Fourth sentence is.mp3]", lines[2])

    def test_audio_alignment_skips_extra_unmatched_card_and_preserves_duplicate_prefixes(self):
        gen = AnkiPackageGenerator(
            AudioRepository(self.inputs_path),
            TextParser(self.inputs_path, log_callback=self.mock_logger),
            log_callback=self.mock_logger,
        )
        pairs = [
            ("I can't <u><b>cope with</b></u> all of this uncertainty.", "Não consigo aguentar."),
            ("Phantom unmatched card here.", "Frase extra."),
            ("I don't think I can <u><b>cope with</b></u> any more trouble.", "Acho que não consigo suportar."),
            ("I can't <u><b>cope with</b></u> your being late anymore.", "Não posso mais suportar."),
        ]
        audios = [
            "9 - I can't cope with.mp3",
            "10 - I don't think I can.mp3",
            "11 - I can't cope with.mp3",
        ]

        aligned = gen._align_pairs_and_audios(pairs, audios)
        self.assertEqual(len(aligned), 3)
        self.assertEqual(aligned[0], (pairs[0], audios[0]))
        self.assertEqual(aligned[1], (pairs[2], audios[1]))
        self.assertEqual(aligned[2], (pairs[3], audios[2]))
        self.assertTrue(any("[Warning]" in log for log in self.logs))


if __name__ == "__main__":
    unittest.main()