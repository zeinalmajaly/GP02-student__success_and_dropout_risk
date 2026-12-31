"""Display labels from UCI dataset 697. Keep original codes in requests and exports."""

COURSES = {
    "33": "Biofuel Production Technologies", "171": "Animation and Multimedia Design",
    "8014": "Social Service (evening)", "9003": "Agronomy", "9070": "Communication Design",
    "9085": "Veterinary Nursing", "9119": "Informatics Engineering", "9130": "Equinculture",
    "9147": "Management", "9238": "Social Service", "9254": "Tourism", "9500": "Nursing",
    "9556": "Oral Hygiene", "9670": "Advertising and Marketing Management",
    "9773": "Journalism and Communication", "9853": "Basic Education", "9991": "Management (evening)",
}

CATEGORIES = {
    "Daytime/evening attendance": ["Evening", "Daytime"],
    "Gender": ["Female", "Male"],
    "Marital status": [None, "Single", "Married", "Widowed", "Divorced", "Facto union", "Legally separated"],
}


def course_label(code):
    name = COURSES.get(str(code))
    return f"{name} ({code})" if name else str(code or "Not available")


def category_label(key, value):
    code = str(int(value)) if isinstance(value, float) and value.is_integer() else str(value)
    labels = CATEGORIES[key]
    if code.isdecimal() and int(code) < len(labels) and labels[int(code)]:
        return labels[int(code)]
    return f"Code {code}"
