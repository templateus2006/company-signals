import unittest

from generator import site
from generator.crawlers import _is_site
from generator.robots import bot_access, parse

COMPANY = {
    'ats': 'greenhouse', 'slug': 'acme', 'name': 'Acme <script>', 'countries': ['US'],
    'boardUrl': 'https://job-boards.greenhouse.io/acme', 'openJobs': 12, 'remoteJobs': 3, 'sampledJobs': 12,
    'departments': [('Engineering', 7)], 'locations': [('Remote', 3)],
    'newestJobs': [{'title': 'Engineer "x"', 'location': 'Berlin', 'department': 'Eng', 'url': 'javascript:alert(1)', 'posted': '2026-12-20'}],
    'newestPosted': '2026-12-20',
}


class SiteTest(unittest.TestCase):
    def test_company_page_escapes_untrusted_text(self):
        html = site.render_company(COMPANY, 10, '2026-12-23')
        self.assertNotIn('<script>', html)
        self.assertIn('Acme &lt;script&gt;', html)
        self.assertNotIn('javascript:', html)
        self.assertIn('+2 since last week', html)
        self.assertIn('https://apify.com/andtsc/career-site-jobs', html)
        self.assertIn('<link rel="canonical" href="https://templateus2006.github.io/company-signals/ats/greenhouse/acme/">', html)

    def test_site_page_verdicts(self):
        robots = parse('User-agent: GPTBot\nDisallow: /\n\nUser-agent: *\nAllow: /\n')
        rows = bot_access(robots, [])
        s = {'domain': 'example.com', 'rank': 5, 'robots': 'ok', 'robotsUrl': 'https://example.com/robots.txt', 'llmsTxt': True,
             'bots': rows, 'groups': [{'agents': ['GPTBot'], 'disallow': ['/'], 'allow': []}], 'contentSignals': [], 'checkedAt': '2026-12-23'}
        html = site.render_site(s, set(), '2026-12-23')
        self.assertIn('Yes. example.com blocks GPTBot', html)
        self.assertIn('Now blocks GPTBot', html)
        self.assertIn('https://apify.com/andtsc/ai-geo-site-audit', html)

    def test_links_use_project_base_path(self):
        self.assertEqual(site.href('/ats/'), '/company-signals/ats/')
        self.assertEqual(site.site_path('bbc.co.uk'), '/ai-crawlers/site/bbc.co.uk/')

    def test_is_site(self):
        self.assertTrue(_is_site('bbc.co.uk'))
        self.assertTrue(_is_site('x.com'))
        self.assertFalse(_is_site('play.google.com'))
        self.assertFalse(_is_site('d1.cloudfront.net'))
        self.assertFalse(_is_site('pornhub.com'))


if __name__ == '__main__':
    unittest.main()
