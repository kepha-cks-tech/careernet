# logic.py

# --- 1. CONSTANTS & DATA (From PDF) ---
# A-Level Points
GRADE_POINTS = {'A': 6, 'B': 5, 'C': 4, 'D': 3, 'E': 2, 'O': 1, 'F': 0}

# O-Level Weights (Prompt Spec: A/B=0.3, C/D=0.2, E=0.1)
# Mapping standard UNEB grades (1-9) and Letter grades
O_LEVEL_WEIGHTS = {
    '1': 0.3, '2': 0.3, 'A': 0.3, 'B': 0.3,  # Distinction
    '3': 0.2, '4': 0.2, '5': 0.2, '6': 0.2, 'C': 0.2, 'D': 0.2, # Credit
    '7': 0.1, '8': 0.1, 'E': 0.1, # Pass
    '9': 0.0, 'F': 0.0 # Fail
}

# Course Database (Extracted from PDF Section 3, 4, 5)
COURSE_DATABASE = [
    {
        "name": "Bachelor of Medicine and Bachelor Surgery", "code": "MAM",
        "essential": ["Biology", "Chemistry"], "relevant": ["Math", "Physics"],
        "desirable": ["General Paper", "Sub-Maths"],
        "cutoffs": {"M": 43.9, "F": 39.8} # 2023/2024 PDF Data
    },
    {
        "name": "Bachelor of Science in Civil Engineering", "code": "CIV",
        "essential": ["Math", "Physics"], "relevant": ["Chemistry", "Economics", "Geography", "Technical Drawing"],
        "desirable": ["General Paper"],
        "cutoffs": {"M": 42.0, "F": 23.4}
    },
    {
        "name": "Bachelor of Laws", "code": "LAW",
        "essential": ["History", "Divinity", "Literature"], # Weighting usually takes best 2 of specific arts
        "relevant": ["Economics", "Geography", "General Paper"],
        "desirable": ["Sub-Maths"],
        "cutoffs": {"M": 58.0, "F": 56.0} # Weight roughly calculated from % in PDF
    },
    # Add more courses from PDF here...
]

# --- 2. CALCULATION SERVICES ---

def calculate_olevel_bonus(grades_dict):
    """
    Calculates O-Level bonus.
    Input: {'Math': '1', 'English': 'B', ...}
    Logic: Best 10 subjects.
    """
    weights = []
    for sub, grade in grades_dict.items():
        g = str(grade).upper()
        w = O_LEVEL_WEIGHTS.get(g, 0.0)
        weights.append(w)
    
    # Select best 10
    weights.sort(reverse=True)
    top_10 = weights[:10]
    return round(sum(top_10), 1)

def compute_weight_for_course(student_a_levels, course, gender, subsidiaries_passed):
    """
    Computes admission weight for a specific course.
    Formula: (A-Level Points * Factors) + O-Level + Subsidiary + Gender Bonus
    """
    # 1. Essential Subjects (Factor x3)
    essential_pts = 0
    essential_subs = course['essential']
    
    # For courses with >2 essentials (rare), take best 2
    valid_essentials = [s for s in essential_subs if s in student_a_levels]
    
    # If student doesn't have the essential subjects, they don't qualify
    if len(valid_essentials) < 2 and len(essential_subs) >= 2:
        return 0 

    # Sort by grade points to get best 2
    sorted_ess = sorted(valid_essentials, key=lambda x: GRADE_POINTS.get(student_a_levels[x], 0), reverse=True)
    
    # Take top 2 essential subjects
    for sub in sorted_ess[:2]:
        grade = student_a_levels[sub]
        essential_pts += GRADE_POINTS.get(grade, 0)
    
    weight = essential_pts * 3

    # 2. Relevant Subject (Factor x2)
    # Best subject in relevant list not used in essential
    relevant_pts = 0
    best_relevant_sub = None
    for sub, grade in student_a_levels.items():
        if sub in course['relevant'] and sub not in essential_subs:
            pts = GRADE_POINTS.get(grade, 0)
            if pts > relevant_pts:
                relevant_pts = pts
                best_relevant_sub = sub
    
    weight += (relevant_pts * 2)

    # 3. Desirable Subject (Factor x1)
    # Best subject in desirable list not used above
    desirable_pts = 0
    for sub, grade in student_a_levels.items():
        if sub in course['desirable'] and sub != best_relevant_sub and sub not in essential_subs:
            pts = GRADE_POINTS.get(grade, 0)
            if pts > desirable_pts:
                desirable_pts = pts
    
    weight += desirable_pts

    # 4. Bonuses
    # Subsidiary Bonus (+1 per passed subsidiary)
    sub_bonus = subsidiaries_passed * 1.0
    
    # Gender Bonus (+1.5 for Female)
    gender_bonus = 1.5 if gender == 'F' else 0.0

    # Total (O-Level added later in the route, here we return A-Level Total)
    total_alevel = weight + sub_bonus + gender_bonus
    return total_alevel

def get_student_report(student_data):
    """
    Generates full eligibility report.
    student_data: { 'a_levels': {}, 'o_levels': {}, 'gender': 'M', 'subs': 1 }
    """
    o_bonus = calculate_olevel_bonus(student_data['o_levels'])
    report = []

    for course in COURSE_DATABASE:
        a_level_weight = compute_weight_for_course(
            student_data['a_levels'], 
            course, 
            student_data['gender'], 
            student_data['subs']
        )
        
        if a_level_weight == 0:
            continue # Doesn't qualify for essentials

        total_weight = a_level_weight + o_bonus
        
        # Eligibility Check
        cutoff = course['cutoffs'].get(student_data['gender'], 40.0)
        status = "❌ Not Qualified"
        gap = 0
        
        if total_weight >= cutoff:
            status = "✅ Qualified"
        else:
            gap = cutoff - total_weight
            if gap <= 2.0:
                status = "⚠️ Borderline"

        report.append({
            "course": course['name'],
            "code": course['code'],
            "weight": total_weight,
            "cutoff": cutoff,
            "status": status,
            "gap": gap
        })
    
    # Sort by weight descending
    report.sort(key=lambda x: x['weight'], reverse=True)
    return report, o_bonus

# --- 3. PREDICTION ENGINE ---

def predict_requirements(student_data, course_code):
    """
    Calculates what grades are needed to qualify for a specific course.
    """
    course = next((c for c in COURSE_DATABASE if c['code'] == course_code), None)
    if not course:
        return None

    o_bonus = calculate_olevel_bonus(student_data['o_levels'])
    current_report, _ = get_student_report(student_data)
    
    target_course_data = next((r for r in current_report if r['code'] == course_code), None)
    
    if target_course_data['status'] == "✅ Qualified":
        return {"needed": "Already Qualified", "gap": 0}

    gap = target_course_data['gap']
    suggestions = []

    # Logic: Where can we find 'gap' points?
    # Essential subjects have highest multiplier (x3).
    # Improving 1 grade (e.g., C to B) in Essential = +1 point raw * 3 = +3 weight.
    
    a_levels = student_data['a_levels']
    for sub in course['essential']:
        if sub in a_levels:
            current_pts = GRADE_POINTS.get(a_levels[sub], 0)
            if current_pts < 6: # Not an A
                gain_per_step = 3
                if gain_per_step >= gap:
                    suggestions.append(f"Improve {sub} by 1 grade (e.g., from {a_levels[sub]} to next level).")
    
    return {
        "needed": f"Need {round(gap, 1)} more points.",
        "suggestions": suggestions,
        "gap": gap
    }