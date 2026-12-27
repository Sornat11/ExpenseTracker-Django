from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from apps.expenses.models import CategoryRule, Expense


class CsvImportTests(TestCase):
    def test_csv_upload_preview_commit_and_duplicate_detection(self):
        csv_content = (
            "Data operacji;Opis;Kwota;Kategoria\n"
            "2025-02-01;Biedronka;-45,50 PLN;Groceries\n"
            "2025-02-02;Salary;5000,00 PLN;Income\n"
        ).encode('utf-8')

        upload = SimpleUploadedFile('bank.csv', csv_content, content_type='text/csv')
        resp_upload = self.client.post(
            reverse('expenses:csv-import'),
            {'action': 'upload', 'csv_file': upload, 'sign_mode': 'negative_only'},
            follow=True
        )
        self.assertEqual(resp_upload.status_code, 200)
        self.assertEqual(resp_upload.context['counts']['ready'], 1)
        self.assertEqual(resp_upload.context['counts']['skipped'], 1)

        resp_commit = self.client.post(
            reverse('expenses:csv-import'),
            {'action': 'commit', 'col_date': '0', 'col_name': '1', 'col_amount': '2', 'col_category': '3', 'sign_mode': 'negative_only'},
            follow=True
        )
        self.assertEqual(resp_commit.status_code, 200)
        self.assertEqual(Expense.objects.count(), 1)
        exp = Expense.objects.first()
        self.assertEqual(exp.name, 'Biedronka')
        self.assertEqual(float(exp.amount), 45.50)
        self.assertEqual(exp.category.name, 'Groceries')

        upload2 = SimpleUploadedFile('bank.csv', csv_content, content_type='text/csv')
        resp_dup = self.client.post(
            reverse('expenses:csv-import'),
            {'action': 'upload', 'csv_file': upload2, 'sign_mode': 'negative_only'},
            follow=True
        )
        self.assertEqual(resp_dup.context['counts']['ready'], 0)
        self.assertEqual(resp_dup.context['counts']['duplicate'], 1)

    def test_pko_bp_csv_format_with_blokada_and_multi_column_description(self):
        pko_csv = (
            '"Data operacji","Data waluty","Typ transakcji","Kwota","Waluta","Saldo po transakcji","Opis transakcji","","","","",""\n'
            '"","2026-12-26","Blokada","-3.61","PLN","W rozliczeniu","Tytuł: BLIK INTERNET: ALLEGRO.PL  ","Lokalizacja: Adres: allegro.pl","","","",""\n'
            '"2026-12-24","2026-12-23","Zakup w terminalu - kod mobilny","-34.50","PLN","+3946.77","Tytuł: 00000095744409316  ","Numer telefonu: 48695140724","Lokalizacja: Adres: ZABKA ZH005 K.1 Miasto: KRASOCIN Kraj: POLSKA","\'Operacja: 00000095744409316","",""\n'
            '"2026-12-23","2026-12-23","Przelew na telefon przychodz. zew.","-379.21","PLN","+6559.06","Rachunek odbiorcy: 79 1140 2004 0000 3102 7915 6647","Nazwa odbiorcy: BASIA MATCZAK","Tytuł: GAZ  OD: 48695140724 DO: 485*****140","","",""\n'
            '"2026-12-23","2026-12-23","Przelew na konto","+5896.49","PLN","+6938.27","Rachunek nadawcy: 46 1600","Nazwa nadawcy: COMARCH","Tytuł: Wynagrodzenie","","",""\n'
        ).encode('cp1250')

        upload = SimpleUploadedFile('pko.csv', pko_csv, content_type='text/csv')
        resp = self.client.post(
            reverse('expenses:csv-import'),
            {'action': 'upload', 'csv_file': upload, 'sign_mode': 'negative_only'},
            follow=True
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context['counts']['ready'], 3)
        self.assertEqual(resp.context['counts']['skipped'], 1)
        self.assertEqual(resp.context['counts']['invalid'], 0)

        preview = resp.context['preview_rows']
        self.assertEqual(preview[0]['date'], '2026-12-26')
        self.assertEqual(preview[0]['name'], 'allegro.pl')
        self.assertEqual(preview[0]['category'], 'Shopping')
        self.assertEqual(preview[1]['name'], 'ZABKA ZH005 K.1')
        self.assertEqual(preview[1]['category'], 'Food & Groceries')
        self.assertEqual(preview[2]['name'], 'BASIA MATCZAK - GAZ')
        self.assertEqual(preview[2]['category'], 'Bills & Utilities')

    def test_inline_edit_and_save_category_rule_applies_to_matching_rows(self):
        csv_content = (
            "Data;Opis;Kwota\n"
            "2026-12-01;MY CUSTOM SHOP;-25.00\n"
            "2026-12-05;MY CUSTOM SHOP;-40.00\n"
        ).encode('utf-8')

        upload = SimpleUploadedFile('custom.csv', csv_content, content_type='text/csv')
        self.client.post(
            reverse('expenses:csv-import'),
            {'action': 'upload', 'csv_file': upload, 'sign_mode': 'negative_only'},
            follow=True
        )

        resp_preview = self.client.post(
            reverse('expenses:csv-import'),
            {
                'action': 'preview',
                'col_date': '0',
                'col_name': '1',
                'col_amount': '2',
                'sign_mode': 'negative_only',
                'auto_categorize': 'on',
                'row_name_1': 'MY CUSTOM SHOP',
                'row_category_1': 'Hobbies',
                'save_rule_1': 'on',
            },
            follow=True
        )
        self.assertEqual(resp_preview.status_code, 200)
        self.assertTrue(CategoryRule.objects.filter(keyword='MY CUSTOM SHOP', category__name='Hobbies').exists())
        preview = resp_preview.context['preview_rows']
        self.assertEqual(preview[0]['category'], 'Hobbies')
        self.assertEqual(preview[1]['category'], 'Hobbies')

    def test_csv_preview_pagination_and_uncategorized_counts(self):
        rows = ["Data;Opis;Kwota"]
        for i in range(105):
            rows.append(f"2026-12-01;UNKNOWN STORE {i};-10.00")
        csv_content = "\n".join(rows).encode('utf-8')

        upload = SimpleUploadedFile('many.csv', csv_content, content_type='text/csv')
        self.client.post(
            reverse('expenses:csv-import'),
            {'action': 'upload', 'csv_file': upload, 'sign_mode': 'negative_only'},
            follow=True
        )
        resp_p1 = self.client.get(reverse('expenses:csv-import'))
        self.assertEqual(len(resp_p1.context['preview_rows']), 100)
        self.assertEqual(resp_p1.context['counts']['uncategorized'], 105)

        resp_p2 = self.client.get(reverse('expenses:csv-import'), {'preview_page': 2, 'preview_filter': 'uncategorized'})
        self.assertEqual(len(resp_p2.context['preview_rows']), 5)

        Expense.objects.create(name='No Cat', amount=12.34, date='2026-12-01')
        resp_list = self.client.get(reverse('expenses:expense-list'))
        self.assertEqual(resp_list.context['uncategorized_count'], 1)

    def test_rule_keyword_normalization_and_local_tfidf_classifier(self):
        from apps.expenses.services import extract_rule_keyword
        from apps.imports.services.ml_categorizer import LocalExpenseClassifier

        self.assertEqual(extract_rule_keyword('ROSSMANN 10 (000483849 748384)'), 'ROSSMANN')
        self.assertEqual(extract_rule_keyword('ZABKA ZH005 K.1'), 'ZABKA')

        clf = LocalExpenseClassifier([
            ('GREEN MARKET KRAKOW', 'Food & Groceries'),
            ('BLUE GYM FITNESS', 'Health'),
        ])
        self.assertEqual(clf.predict('GREEN MARKET WARSZAWA'), 'Food & Groceries')
        self.assertEqual(clf.predict('BLUE GYM KRAKOW'), 'Health')
        self.assertEqual(clf.predict('ZZZZZ UNKNOWN'), '')
