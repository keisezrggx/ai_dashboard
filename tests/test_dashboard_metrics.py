from contextlib import chdir
from datetime import date
from pathlib import Path
from shutil import copy2
from tempfile import TemporaryDirectory
from unittest import TestCase, expectedFailure
import wave

import pandas as pd
from PIL import Image
from streamlit.testing.v1 import AppTest

from dashboard_metrics import (
    aggregate_csat_dual,
    aggregate_sum,
    aggregate_table_with_granularity,
    aggregation_ratio,
)


class DashboardMetricsTests(TestCase):
    def test_success_rate_uses_grouped_counts_and_handles_zero_connections(self):
        source = pd.DataFrame({
            'Date': ['2026-01-01', '2026-01-01', '2026-01-02'],
            'Connected to robot': ['20', '80', '0'],
            'Number of exit queues': ['0', '10', '0'],
            'Total handle robot': ['20', '50', '0'],
        })
        original = source.copy()

        result = aggregation_ratio(source, 'Date', 'Daily')

        self.assertEqual(result.loc[0, 'Robot Success ratio'], 60.0)
        self.assertTrue(pd.isna(result.loc[1, 'Robot Success ratio']))
        pd.testing.assert_frame_equal(source, original)

    def test_daily_csat_uses_a_mean_and_keeps_dates_from_either_side(self):
        before = pd.DataFrame({
            'Date': ['2026-01-01', '2026-01-01'],
            'CSAT [Before]': [2.0, 4.0],
            'Total Responden': [1, 3],
        })
        after = pd.DataFrame({'Date': ['2026-01-02'], 'CSAT [After]': [4.0]})

        result = aggregate_csat_dual(before, after, 'Date', 'Daily')

        self.assertEqual(result['Date'].tolist(), [date(2026, 1, 1), date(2026, 1, 2)])
        self.assertEqual(result.loc[0, 'CSAT [Before]'], 3.0)
        self.assertTrue(pd.isna(result.loc[0, 'CSAT [After]']))
        self.assertTrue(pd.isna(result.loc[1, 'CSAT [Before]']))
        self.assertEqual(result.loc[1, 'CSAT [After]'], 4.0)

    def test_monthly_csat_weights_respondents_and_falls_back_to_mean(self):
        before = pd.DataFrame({
            'Date': ['2026-01-01', '2026-01-08'],
            'CSAT [Before]': ['2.0', '4.0'],
            'Total Responden': ['1', '3'],
        })
        after = pd.DataFrame({
            'Date': ['2026-01-02', '2026-01-09'],
            'CSAT [After]': [3.0, 5.0],
            'Total Responden': [0, 0],
        })

        result = aggregate_csat_dual(before, after, 'Date', 'Monthly')

        self.assertEqual(result['Date'].tolist(), [pd.Timestamp('2026-01-01')])
        self.assertEqual(result.loc[0, 'CSAT [Before]'], 3.5)
        self.assertEqual(result.loc[0, 'CSAT [After]'], 4.0)

    def test_weekly_feedback_chart_and_table_use_the_selected_start_date(self):
        source = pd.DataFrame({
            'Date': ['2026-01-03', '2026-01-09', '2026-01-10'],
            'Category': ['Billing', 'Billing', 'Billing'],
            'Dislikes': [2, 3, 4],
        })
        start, end = '2026-01-03', '2026-01-13'

        chart = aggregate_sum(source, 'Date', 'Weekly', {'Dislikes': 'sum'}, start, end)
        table = aggregate_table_with_granularity(
            source, 'Category', 'Dislikes', 'Date', 'Weekly', start, end
        )

        self.assertEqual(chart['Date'].tolist(), [pd.Timestamp(start), pd.Timestamp('2026-01-10')])
        self.assertEqual(chart['Dislikes'].tolist(), [5, 4])
        self.assertEqual(table.columns.tolist(), ['Category', '03-09 Jan', '10-13 Jan', 'Total'])
        self.assertEqual(table.iloc[0].tolist(), ['Billing', 5, 4, 9])

    def test_bad_survey_table_counts_rows_and_excludes_out_of_range_data(self):
        source = pd.DataFrame({
            'Date': ['2026-01-01', '2026-01-02', '2026-02-01'],
            'Category': ['Billing', 'Billing', 'Account'],
        })

        result = aggregate_table_with_granularity(
            source, 'Category', date_col='Date', granularity='Monthly',
            start_date='2026-01-01', end_date='2026-01-31',
        )

        self.assertEqual(result.columns.tolist(), ['Category', 'Jan 2026', 'Total'])
        self.assertEqual(result.iloc[0].tolist(), ['Billing', 2, 2])

    @expectedFailure
    def test_weekly_table_includes_afternoon_on_last_day_of_week(self):
        source = pd.DataFrame({
            'Date': ['2026-01-09 15:00'],
            'Category': ['Billing'],
        })

        result = aggregate_table_with_granularity(
            source, 'Category', date_col='Date', granularity='Weekly',
            start_date='2026-01-03', end_date='2026-01-13',
        )

        self.assertEqual(result.iloc[0].tolist(), ['Billing', 1, 1])


REPO_ROOT = Path(__file__).resolve().parents[1]
EARLIER_MEETING = date(2026, 1, 12)
NO_MEETING = date(2026, 1, 13)
SAMPLE_SCREENSHOT = 'screenshots/sample.png'
SAMPLE_AUDIO = 'audio/sample.wav'
CSV_INPUTS = {
    'dataset_kula/success_ratio.csv': (
        'Date,Connected to robot,Number of exit queues,Total handle robot\n'
        '01-Jan-2026,50,5,40\n06-Jan-2026,55,4,43\n15-Jan-2026,60,5,48\n'
    ),
    'dataset_kula/csat_before_takeout.csv': (
        'Date,CSAT [Before],Total Responden\n2026-01-06,3.8,10\n2026-01-15,4.1,11\n'
    ),
    'dataset_kula/csat_after_takeout.csv': (
        'Date,CSAT [After],Total Responden\n2026-01-06,4.0,8\n2026-01-15,4.3,9\n'
    ),
    'dataset_kula/bad_survey.csv': (
        'Conversation Start Time,Business Type,Sub Category,QC Result\n'
        '2026-01-06 10:00,ASI,Billing,Needs Review\n2026-01-12 11:00,AFI,Account,Confirmed\n'
    ),
    'dataset_kula/kula_like_dislike.csv': (
        'Date,Code,Manual Check [business],solved_num,unsolved_num,Team/Category,Background detail\n'
        '2026-01-06,1,ASI,12,3,Billing,Example question\n'
        '2026-01-06,0,No Differentiated,10,2,Account,Example follow-up\n'
        '2026-01-12,1,AFI,15,2,Account,Example question\n'
        '2026-01-15,0,No Differentiated,13,1,Billing,Example follow-up\n'
    ),
    'dataset_qc/sampling_agent.csv': (
        'tanggal_pengerjaan,tanggal_meeting,nama_qc,nama_sampling,asi/afi,chat_id,code_robot,'
        'result_qc,result_qc_ubah,file_screenshot,file_screenshot_2,file_screenshot_3\n'
        '2026-01-11,2026-01-12,Reviewer,Reza,ASI,CHAT-EARLY,1,Pending,Confirmed,sample.png,sample.png,sample.png\n'
        '2026-01-13,2026-01-14,Reviewer,Neneng,ASI,CHAT-LATEST,1,Pending,Confirmed,sample.png,sample.png,sample.png\n'
        '2026-01-13,2026-01-14,Reviewer,Reza,AFI,CHAT-OTHER,1,Pending,Confirmed,sample.png,sample.png,sample.png\n'
    ),
    'dataset_qc/sampling_voice_labelling.csv': (
        'tanggal_meeting,checker,file_screenshot,file_audio,result,notes,id annotating\n'
        '2026-01-12,Azer,sample.png,sample.wav,Confirmed,Earlier case,VOICE-EARLY\n'
        '2026-01-14,Reza,sample.png,sample.wav,Confirmed,First case,VOICE-FIRST\n'
        '2026-01-14,Reza,sample.png,sample.wav,Needs Review,Second case,VOICE-SECOND\n'
        '2026-01-14,Azer,sample.png,sample.wav,Confirmed,Other presenter,VOICE-OTHER\n'
    ),
    'dataset_qc/sampling_hotline.csv': (
        'tanggal_meeting,agent_sampling,checker,asi/afi,call_id,detik,hasil_pemeriksaan_kualitas,'
        'alasan,file_screenshot,file_audio\n'
        '2026-01-12,Reza,Reviewer,ASI,CALL-EARLY,1,Confirmed,Earlier case,sample.png,sample.wav\n'
        '2026-01-14,Neneng,Reviewer,ASI,CALL-FIRST,1,Confirmed,<example>,sample.png,sample.wav\n'
        '2026-01-14,Neneng,Reviewer,ASI,CALL-SECOND,2,Needs Review,Second case,sample.png,sample.wav\n'
        '2026-01-14,Reza,Reviewer,AFI,CALL-OTHER,1,Confirmed,Other agent,sample.png,sample.wav\n'
    ),
}


class DashboardAppTests(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(chdir(self.root))
        for name, contents in CSV_INPUTS.items():
            path = self.root / name
            path.parent.mkdir(exist_ok=True)
            path.write_text(contents, encoding='utf-8')

        screenshot = self.root / SAMPLE_SCREENSHOT
        screenshot.parent.mkdir()
        Image.new('RGB', (16, 16), 'navy').save(screenshot)
        audio = self.root / SAMPLE_AUDIO
        audio.parent.mkdir()
        with wave.open(str(audio), 'wb') as sample:
            sample.setparams((1, 2, 8000, 0, 'NONE', 'not compressed'))
            sample.writeframes(b'\x00\x00' * 80)

    def run_page(self, filename):
        relative = Path(filename)
        target = self.root / relative
        target.parent.mkdir(exist_ok=True)
        copy2(REPO_ROOT / relative, target)
        app = AppTest.from_file(str(target), default_timeout=30).run()
        self.assertFalse(app.exception)
        return app

    def assert_no_app_errors(self, app):
        self.assertFalse(app.exception)
        self.assertFalse(app.error)

    def assert_case_navigation(self, app, second_case_id):
        self.assertIn('Case 1 of 2', app.subheader[0].value)
        self.assertTrue(app.button[0].disabled)
        self.assertFalse(app.button[1].disabled)
        app.button[1].click().run()
        self.assert_no_app_errors(app)
        self.assertIn('Case 2 of 2', app.subheader[0].value)
        self.assertTrue(app.button[1].disabled)
        self.assertTrue(any(
            second_case_id in element.value for element in [*app.caption, *app.markdown]
        ))
        app.button[0].click().run()
        self.assert_no_app_errors(app)
        self.assertIn('Case 1 of 2', app.subheader[0].value)

    def test_home_shows_dashboard_navigation_prompt(self):
        app = self.run_page('app.py')

        self.assert_no_app_errors(app)
        self.assertEqual(app.title[0].value, 'AI Dashboard')
        self.assertIn('Select a page from the sidebar.', [item.value for item in app.markdown])

    def test_kula_dashboard_supports_granularity_company_and_date_filters(self):
        app = self.run_page('pages/1_Dashboard.py')

        self.assertEqual(len(app.get('plotly_chart')), 4)
        self.assertEqual(len(app.get('component_instance')), 2)
        self.assertIn('Billing', app.get('component_instance')[0].proto.json_args)
        chart_specs = set()
        for granularity in ('Weekly', 'Monthly', 'Daily'):
            with self.subTest(granularity=granularity):
                app.selectbox[0].set_value(granularity).run()
                self.assert_no_app_errors(app)
                self.assertEqual(len(app.get('plotly_chart')), 4)
                chart_specs.add(app.get('plotly_chart')[0].proto.spec)
        self.assertEqual(len(chart_specs), 3)

        app.sidebar.multiselect[0].set_value(['AFI']).run()
        self.assert_no_app_errors(app)
        survey_table = app.get('component_instance')[0].proto.json_args
        self.assertIn('Account', survey_table)
        self.assertNotIn('Billing', survey_table)

        selected_range = (date(2026, 1, 5), date(2026, 1, 13))
        app.sidebar.date_input[0].set_value(selected_range).run()
        self.assert_no_app_errors(app)
        self.assertEqual(app.sidebar.date_input[0].value, selected_range)

        app.sidebar.radio[0].set_value('Single').run()
        app.sidebar.date_input[1].set_value(EARLIER_MEETING).run()
        self.assert_no_app_errors(app)
        self.assertIn('Account', app.get('component_instance')[0].proto.json_args)
        app.sidebar.date_input[1].set_value(NO_MEETING).run()
        self.assert_no_app_errors(app)
        self.assertNotIn('Account', app.get('component_instance')[0].proto.json_args)

    def test_agent_sample_changes_agent_and_meeting_date(self):
        app = self.run_page('pages/4_Agent_Sample.py')

        self.assert_no_app_errors(app)
        self.assertEqual(app.sidebar.radio[0].options, ['Neneng', 'Reza'])
        self.assertEqual(len(app.get('imgs')), 3)
        self.assertTrue(any('CHAT-LATEST' in item.value for item in app.markdown))

        app.sidebar.radio[0].set_value('Reza').run()
        self.assert_no_app_errors(app)
        self.assertTrue(any('CHAT-OTHER' in item.value for item in app.markdown))

        app.sidebar.date_input[0].set_value(EARLIER_MEETING).run()
        self.assert_no_app_errors(app)
        self.assertTrue(any('CHAT-EARLY' in item.value for item in app.markdown))

        app.sidebar.date_input[0].set_value(NO_MEETING).run()
        self.assert_no_app_errors(app)
        self.assertIn('Tidak ada data', app.warning[0].value)

    def test_voice_labelling_filters_presenter_and_date_and_navigates_cases(self):
        app = self.run_page('pages/5_Voice_Labelling_Sample.py')

        self.assert_no_app_errors(app)
        self.assertEqual((len(app.get('imgs')), len(app.get('audio'))), (1, 1))
        self.assert_case_navigation(app, 'VOICE-SECOND')
        app.button[1].click().run()
        app.radio[0].set_value('Azer').run()
        self.assert_no_app_errors(app)
        self.assertIn('Case 1 of 1', app.subheader[0].value)
        self.assertIn('ID: VOICE-OTHER', [item.value for item in app.caption])

        app.sidebar.date_input[0].set_value(EARLIER_MEETING).run()
        self.assert_no_app_errors(app)
        self.assertIn('ID: VOICE-EARLY', [item.value for item in app.caption])

        app.sidebar.date_input[0].set_value(NO_MEETING).run()
        self.assert_no_app_errors(app)
        self.assertIn('No meeting data', app.warning[0].value)

    def test_hotline_calibration_filters_agent_and_date_and_navigates_cases(self):
        app = self.run_page('pages/7_Hotline_Calibration.py')

        self.assert_no_app_errors(app)
        self.assertEqual((len(app.get('imgs')), len(app.get('audio'))), (1, 1))
        self.assertTrue(any('&lt;example&gt;' in item.value for item in app.markdown))
        self.assert_case_navigation(app, 'CALL-SECOND')

        app.button[1].click().run()
        app.radio[0].set_value('Reza').run()
        self.assert_no_app_errors(app)
        self.assertIn('Case 1 of 1', app.subheader[0].value)
        self.assertTrue(any('CALL-OTHER' in item.value for item in app.markdown))

        app.sidebar.date_input[0].set_value(EARLIER_MEETING).run()
        self.assert_no_app_errors(app)
        self.assertTrue(any('CALL-EARLY' in item.value for item in app.markdown))

        app.sidebar.date_input[0].set_value(NO_MEETING).run()
        self.assert_no_app_errors(app)
        self.assertIn('Tidak ada data', app.warning[0].value)

    def test_voice_labelling_reports_invalid_csv_and_missing_media(self):
        (self.root / SAMPLE_SCREENSHOT).unlink()
        (self.root / SAMPLE_AUDIO).unlink()
        app = self.run_page('pages/5_Voice_Labelling_Sample.py')
        self.assert_no_app_errors(app)
        self.assertEqual(
            [item.value for item in app.warning],
            ['Screenshot file not found: sample.png', 'Audio file not found: sample.wav'],
        )

        csv_path = self.root / 'dataset_qc/sampling_voice_labelling.csv'
        csv_path.write_text('tanggal_meeting\n2026-01-14\n', encoding='utf-8')
        app.run()
        self.assertFalse(app.exception)
        self.assertIn('Missing CSV columns', app.error[0].value)

    def test_hotline_calibration_reports_missing_csv_and_media(self):
        (self.root / SAMPLE_SCREENSHOT).unlink()
        (self.root / SAMPLE_AUDIO).unlink()
        app = self.run_page('pages/7_Hotline_Calibration.py')
        self.assert_no_app_errors(app)
        self.assertEqual([item.value for item in app.info], ['No Audio', 'No image.'])

        (self.root / 'dataset_qc/sampling_hotline.csv').unlink()
        app.run()
        self.assertFalse(app.exception)
        self.assertIn('Cannot load meeting data', app.error[0].value)
