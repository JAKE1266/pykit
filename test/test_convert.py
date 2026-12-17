"""切分与风格转换测试(已知输入→输出锚定)。"""

import unittest

from pykit.namecase_convert import convert, convert_all, split_words
from pykit.namecase_convert import to_camel, to_kebab, to_pascal, to_snake, to_upper


class SplitTest(unittest.TestCase):
    def test_snake(self):
        self.assertEqual(split_words("user_profile_id"), ["user", "profile", "id"])

    def test_kebab(self):
        self.assertEqual(split_words("kebab-case-name"), ["kebab", "case", "name"])

    def test_camel(self):
        self.assertEqual(split_words("userProfileId"), ["user", "profile", "id"])

    def test_pascal(self):
        self.assertEqual(split_words("UserProfile"), ["user", "profile"])

    def test_upper_snake(self):
        self.assertEqual(split_words("USER_PROFILE_ID"), ["user", "profile", "id"])

    def test_acronym(self):
        self.assertEqual(split_words("HTTPServer"), ["http", "server"])
        self.assertEqual(split_words("parseXMLFile"), ["parse", "xml", "file"])

    def test_phrase(self):
        self.assertEqual(split_words("hello world"), ["hello", "world"])

    def test_digits_attached(self):
        self.assertEqual(split_words("user2_name2"), ["user2", "name2"])

    def test_mixed(self):
        self.assertEqual(split_words("user_name-ID"),
                         ["user", "name", "id"])

    def test_punctuation_stripped(self):
        self.assertEqual(split_words("user_name!"), ["user", "name"])

    def test_validation(self):
        with self.assertRaises(TypeError):
            split_words(None)
        with self.assertRaises(ValueError):
            split_words("   ")
        with self.assertRaises(ValueError):
            split_words("---")


class ConvertTest(unittest.TestCase):
    def test_all_styles_from_snake(self):
        self.assertEqual(convert("user_profile_id", "snake"), "user_profile_id")
        self.assertEqual(convert("user_profile_id", "camel"), "userProfileId")
        self.assertEqual(convert("user_profile_id", "pascal"), "UserProfileId")
        self.assertEqual(convert("user_profile_id", "kebab"), "user-profile-id")
        self.assertEqual(convert("user_profile_id", "upper"), "USER_PROFILE_ID")

    def test_from_camel(self):
        self.assertEqual(convert("userProfileId", "snake"), "user_profile_id")
        self.assertEqual(convert("userProfileId", "kebab"), "user-profile-id")
        self.assertEqual(convert("userProfileId", "upper"), "USER_PROFILE_ID")

    def test_from_upper(self):
        self.assertEqual(convert("USER_NAME", "camel"), "userName")
        self.assertEqual(convert("USER_NAME", "pascal"), "UserName")

    def test_from_kebab(self):
        self.assertEqual(convert("kebab-case", "pascal"), "KebabCase")

    def test_acronym_conversion(self):
        self.assertEqual(convert("HTTPServer", "snake"), "http_server")
        self.assertEqual(convert("HTTPServer", "camel"), "httpServer")

    def test_unknown_style(self):
        with self.assertRaises(ValueError):
            convert("x", "misty")

    def test_convert_all_keys(self):
        result = convert_all("user_name")
        self.assertEqual(set(result), {"snake", "camel", "pascal", "kebab", "upper"})

    def test_roundtrip(self):
        for original in ("user_profile_id", "userProfileId", "USER_PROFILE_ID",
                         "user-profile-id"):
            all_styles = convert_all(original)
            self.assertEqual(all_styles["snake"], "user_profile_id", original)


class HelperTest(unittest.TestCase):
    def test_individual_converters(self):
        words = ["user", "profile"]
        self.assertEqual(to_snake(words), "user_profile")
        self.assertEqual(to_camel(words), "userProfile")
        self.assertEqual(to_pascal(words), "UserProfile")
        self.assertEqual(to_kebab(words), "user-profile")
        self.assertEqual(to_upper(words), "USER_PROFILE")


if __name__ == "__main__":
    unittest.main()
