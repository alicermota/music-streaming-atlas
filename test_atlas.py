"""Offline regression checks for the scraper and analytical data."""
import ast
import json
from pathlib import Path
import re
import unicodedata
import unittest
from urllib.parse import urljoin

import pandas as pd
from bs4 import BeautifulSoup
from atlas_analysis import fit_profiles, merge_awards
from collect_awards import read_grammy_profile

HERE = Path(__file__).resolve().parent


class AtlasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        notebook = json.loads((HERE / 'Group17_PDS_2627.ipynb').read_text())
        cls.namespace = dict(re=re, unicodedata=unicodedata, urljoin=urljoin,
                             WIKI_PREFIX='https://en.wikipedia.org/wiki/',
                             MAIN='https://en.wikipedia.org/wiki/Main_Page')
        scraper_cells = [cell for cell in notebook['cells']
                         if ''.join(cell['source']).startswith(('MUSIC_ROLES', 'def place_text_after_date'))]
        for cell in scraper_cells:
            tree = ast.parse(''.join(cell['source']))
            for node in tree.body:
                is_constant = (isinstance(node, ast.Assign)
                               and all(isinstance(t, ast.Name) and t.id in {'STOPWORDS'} for t in node.targets))
                if isinstance(node, ast.FunctionDef) or is_constant:
                    exec(compile(ast.Module(body=[node], type_ignores=[]), '<scraper>', 'exec'), cls.namespace)

    def test_disambiguation_marker_and_stage_name(self):
        checker = self.namespace['is_disambiguation']
        self.assertTrue(checker(BeautifulSoup('<div id="disambigbox"></div>', 'html.parser')))
        self.assertFalse(checker(BeautifulSoup('<table class="infobox"></table>', 'html.parser')))
        self.assertTrue(self.namespace['names_agree']('Queen', 'Queen (band)'))

    def test_no_coordinates_and_bounds(self):
        parse = self.namespace['coordinates_from_page']
        def page(html):
            return BeautifulSoup(html, 'html.parser')
        self.assertEqual(parse(page('<div></div>')), (None, None))
        self.assertEqual(parse(page('<span id="coordinates"><span class="geo">38.7; -9.1</span></span>')), (38.7, -9.1))
        self.assertEqual(parse(page('<span id="coordinates"><span class="geo">180; -9.1</span></span>')), (None, None))

    def test_awards_distinguish_zero_and_unavailable(self):
        artists = pd.DataFrame({'Artist ID': [229, 449, 1000], 'Career Length': [20, 20, 0],
                                'Debut Year': [2006, 2006, 2026], 'Total Streams (billions)': [10, 4, 2]})
        records = pd.DataFrame({'Artist ID': [229, 449, 1000],
                                'Grammy artist URL': ['https://www.grammy.com/artists/a/1/', None,
                                                      'https://www.grammy.com/artists/b/2/'],
                                'Grammy wins': [0, None, 1],
                                'Match status': ['Verified', 'Unavailable', 'Verified'],
                                'Archive review': [None, None, None]})
        table = merge_awards(artists, records)
        self.assertEqual(table['Awards status'].tolist(), ['Zero on record', 'Unavailable', 'At least one on record'])
        self.assertEqual(table.loc[0, 'Awards per year'], 0)
        self.assertTrue(pd.isna(table.loc[2, 'Awards per year']))
        records.loc[1, 'Match status'] = 'Archive no matched win'
        records.loc[1, 'Grammy wins'] = 0
        self.assertEqual(merge_awards(artists, records).loc[1, 'Awards status'], 'No matched win (archive)')

    def test_grammy_profile_reads_wins_only(self):
        html = '<h1>Artist</h1><div><p>Wins</p><p>3</p></div><div><p>Nominations</p><p>12</p></div>'
        self.assertEqual(read_grammy_profile(html), ('Artist', 3))
        self.assertIsNone(read_grammy_profile('<h1>Artist</h1><p>Nominations</p><p>12</p>'))

    def test_profiles_compare_both_counts(self):
        artists = pd.DataFrame({'Artist ID': range(15), 'Artist Name': [f'Artist {i}' for i in range(15)],
                                'Career Length': [6, 7, 9, 8, 6, 15, 16, 15, 19, 20, 45, 50, 51, 52, 48],
                                'Collaborative (%)': [3, 5, 6, 8, 7, 95, 92, 82, 88, 85, 6, 2, 1, 3, 7],
                                'Total Streams (billions)': range(1, 16)})
        fit, checks, summary, k = fit_profiles(artists)
        self.assertEqual(checks['Profiles'].tolist(), [3, 4])
        self.assertEqual(summary.groupby('Profiles')['Artists'].sum().tolist(), [15, 15])
        self.assertEqual(fit['Archetype'].nunique(), k)


if __name__ == '__main__':
    unittest.main()
