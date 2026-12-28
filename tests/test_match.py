from jirah import match as M, rules as R


def test_the_same_amount_in_different_spellings():
    for a, b in [
        ("Rs. 1,649.00", "1649"),
        ("₹ 1,24,850.50", "124850.5"),
        ("25 665 00", "25,665.00"),
        ("1 24 850 00", "1,24,850.00"),
        ("12 500", "12,500"),
        ("-500", "500"),
        ("One Lakh Twenty Four Thousand Eight Hundred Fifty", "124850"),
    ]:
        assert M.same(a, b, "money"), (a, b)


def test_labels_without_their_value():
    for text, value, typ, want in (
        ("TOTAL: 20,000", "20,000", "rupiah", "TOTAL"),
        ("NONE", "5", "id", ""),
        ("20.000", "20,000", "rupiah", ""),
        ("A/c No. :", "77273", "id", "A/c No"),
        ("खाता संख्या", "77", "id", "खाता संख्या"),
        ("No label is printed", "5", "id", ""),
        (None, "5", "id", ""),
    ):
        assert M.label(text, value, typ) == want


def test_currency_signs_in_every_position():
    for t in (
        "RM8.35",
        "RM 8.35",
        "rm8.35",
        "MYR8.35",
        "$8.35",
        "₹8.35",
        "Rs.8.35",
        "Rs8.35",
        "8.35/-",
        "INR 8.35",
        "-RM8.35",
        "Rs 8.35/-",
    ):
        assert M.numbers(t)[0] in (8.35, -8.35) and M.same(t, "8.35", "money"), t
    assert M.same("Rp58000.00", "Rp 58000.00", "rupiah")
    assert M.same("Rp194,726", "194.726", "rupiah")
    assert M.holds("TOTAL RM8.35 CASH RM10.00", "8.35", "money")
    assert M.numbers("ARM8 HRS5") == []


def test_one_wrong_digit_is_a_different_amount():
    for a, b in [("1,649.00", "1,646.00"), ("71000", "7000"), ("25 665 00", "25 655 00"), ("45,000", "4,500")]:
        assert not M.same(a, b, "money"), (a, b)


def test_two_numbers_side_by_side_are_not_joined():
    assert M.numbers("183 units 6.9") == [183, 6.9]
    assert M.numbers("40576 183") == [40576, 183]
    assert M.numbers("100 33 055") == [100, 33, 55]
    assert M.holds("45 500", "45", "number")


def test_rupiah_uses_points_between_thousands():
    assert M.same("Rp 45.500", "45,500", "rupiah")
    assert not M.same("45.500", "45.5", "rupiah")


def test_dates_are_compared_as_days_in_indian_order():
    assert M.day("27/11/2026") == M.day("27 Nov 2026") == M.day("27-11-26") == M.day("2026-11-27") == "2026-11-27"
    assert M.day("31/02/2026") is None
    assert not M.same("04-01-2025", "09-01-2025", "date")


def test_titles_do_not_change_a_name():
    assert M.same("Smt. Rekha Devi", "REKHA DEVI", "name")
    assert not M.same("Omkar Behera", "Omkar Bhalera", "name")


def test_declining_to_answer():
    assert M.silent("NOT ON PAGE") == "missing"
    assert M.silent("") == "missing"
    assert M.silent("null") == "missing"
    assert M.silent("<illegible_complete></illegible_complete>") == "unreadable"
    assert M.silent("<illegible_partial>4512</illegible_partial>") is None
    assert M.silent("Nilima Das") is None


def test_a_value_inside_a_longer_line():
    assert M.holds("Bill date 27/11/2026", "2026-11-27", "date")
    assert M.holds("A/c No. 77273094224362", "7727 3094 2243 62", "id")
    assert not M.holds("77273094224363", "77273094224362", "id")


def test_codes_with_a_fixed_shape():
    assert R.shape("IFSC code", "NVGB0979565", "id") is True
    assert R.shape("IFSC code", "NVGBO979565", "id") is False
    assert R.shape("GSTIN of the seller", "27AAPFU0939F1ZV", "id") is True
    assert R.shape("GSTIN of the seller", "27AAPFU0939F1ZW", "id") is False
    assert R.shape("PIN code", "015033", "id") is False
    assert R.shape("consumer's mobile number", "97284138946", "id") is False
    assert R.shape("account number", "123", "id") is None


def test_numbers_in_words_and_back():
    for n in (0, 7, 20, 38, 100, 110, 349, 1000, 7509, 97431, 124850, 1200000, 10000000):
        assert M.from_words(M.to_words(n)) == n
    assert M.to_words(124850) == "One Lakh Twenty Four Thousand Eight Hundred Fifty"


def test_hindi_text_is_compared_letter_by_letter():
    assert M.same("राठौ\u095c", "राठौड\u093c", "name")  # one letter with its dot, stored in two ways
    assert M.same("श्री विकास जमातिया", "विकास जमातिया", "name")
    assert not M.same("विकास जमातिया", "विकाश जमातिया", "name")
    assert M.same("रु. १,२४,८५०.५०", "124850.5", "money") and M.same("रुपये 968.00", "968", "money")
    assert M.same("२८/०४/२०२४", "2024-04-28", "date")
    assert M.foreign("नफीसा चकमा") and not M.foreign("Nafisa Chakma, José ₹ 12")
