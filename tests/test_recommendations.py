import unittest

from backend.analysis.recommendations import recommend_companies


class ComparableEmployerTests(unittest.TestCase):
    def test_returns_official_career_sites_for_a_detected_role(self):
        items = recommend_companies(
            "We are hiring a software engineer with Python, cloud and AI experience."
        )
        self.assertTrue(items)
        self.assertLessEqual(len(items), 5)
        for item in items:
            self.assertIn("careers_url", item)
            self.assertTrue(item["careers_url"].startswith("https://"))
            self.assertFalse(item["live_opening"])

    def test_does_not_recommend_the_named_company(self):
        items = recommend_companies(
            "Microsoft is offering a software engineer role."
        )
        self.assertNotIn("Microsoft", {item["company"] for item in items})

    def test_recommendations_do_not_claim_live_vacancies(self):
        items = recommend_companies("Data analyst internship")
        self.assertTrue(items)
        self.assertTrue(all(item["live_opening"] is False for item in items))

    def test_generic_email_text_does_not_trigger_ai_role_match(self):
        self.assertEqual(
            recommend_companies("Please reply to this email with your availability."),
            [],
        )

    def test_generic_message_without_role_returns_no_employers(self):
        self.assertEqual(
            recommend_companies("We have an opportunity. Please contact our team."),
            [],
        )

    def test_ai_abbreviation_matches_as_a_complete_term(self):
        self.assertTrue(recommend_companies("AI engineer internship"))


if __name__ == "__main__":
    unittest.main()
