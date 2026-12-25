#!/usr/bin/env python3
"""Write the data files of the tutorial: python3 data/generate.py

small set   students.csv courses.csv instructors.csv prerequisites.csv enrollments.csv uni.ttl
big set     big/students.csv big/courses.csv big/enrollments.csv big/big.ttl
extras      careers.ttl (second endpoint for federated queries), courses.json

The big set comes from a fixed random seed, so every run gives identical files.
"""
import csv, json, random
from pathlib import Path

HERE = Path(__file__).parent
BIG = HERE / "big"
BIG.mkdir(exist_ok=True)

STUDENTS = [  # id, name, email, program, start_year
    (1, "Amara Osei", "amara@uni.example", "Data Science", 2023),
    (2, "Ben Carter", "ben@uni.example", "Computer Science", 2023),
    (3, "Chen Li", None, "Data Science", 2024),
    (4, "Diego Ramos", "diego@uni.example", "Statistics", 2024),
    (5, "Elif Kaya", "elif@uni.example", "Computer Science", 2024),
    (6, "Farah Haddad", None, "Data Science", 2023),
    (7, "George Novak", "george@uni.example", "Statistics", 2025),
    (8, "Hana Sato", "hana@uni.example", "Computer Science", 2023),
]
INSTRUCTORS = [(1, "Ines Moreau", "CS"), (2, "Jonas Weber", "STAT"),
               (3, "Kavya Rao", "CS"), (4, "Liam Byrne", "MATH")]
COURSES = [  # id, title, credits, dept, instructor_id
    ("CS101", "Introduction to Programming", 4, "CS", 1),
    ("CS201", "Data Structures", 4, "CS", 1),
    ("CS301", "Databases", 3, "CS", 3),
    ("CS340", "Machine Learning", 3, "CS", 3),
    ("CS450", "Knowledge Graphs", 3, "CS", 3),
    ("CS490", "Capstone Project", 2, "CS", None),
    ("MATH101", "Calculus I", 4, "MATH", 4),
    ("MATH210", "Linear Algebra", 3, "MATH", 4),
    ("STAT200", "Probability and Statistics", 3, "STAT", 2),
    ("STAT310", "Regression Analysis", 3, "STAT", 2),
]
PREREQS = [("CS201", "CS101"), ("CS301", "CS201"), ("CS340", "CS201"),
           ("CS340", "MATH210"), ("CS340", "STAT200"), ("CS450", "CS301"),
           ("CS490", "CS340"), ("CS490", "CS450"), ("MATH210", "MATH101"),
           ("STAT200", "MATH101"), ("STAT310", "MATH210"), ("STAT310", "STAT200")]
# Terms are "year-startmonth": -01 is spring, -08 is fall, so they sort by time.
ENROLLMENTS = [  # student_id, course_id, term, grade (None = in progress)
    (1, "CS101", "2023-08", 3.7), (1, "MATH101", "2023-08", 3.3),
    (1, "CS201", "2024-01", 4.0), (1, "STAT200", "2024-01", 3.7),
    (1, "CS301", "2024-08", 3.7), (1, "CS340", "2025-01", None),
    (2, "CS101", "2023-08", 3.0), (2, "MATH101", "2023-08", 2.3),
    (2, "CS201", "2024-01", 2.7), (2, "CS301", "2024-08", 3.3),
    (2, "CS450", "2025-01", None),
    (3, "CS101", "2024-08", 4.0), (3, "MATH101", "2024-08", 3.7),
    (3, "CS201", "2025-01", None),
    (4, "MATH101", "2024-08", 3.0), (4, "STAT200", "2025-01", None),
    (5, "CS101", "2024-08", 2.0), (5, "CS201", "2025-01", None),
    (6, "MATH101", "2023-08", 4.0), (6, "MATH210", "2024-01", 3.7),
    (6, "STAT200", "2024-01", 4.0), (6, "STAT310", "2024-08", 3.3),
    (8, "CS101", "2023-08", 3.3), (8, "CS201", "2024-01", 3.3),
    (8, "CS301", "2024-08", 4.0), (8, "CS450", "2025-01", None),
]


def write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows(["" if v is None else v for v in r] for r in rows)


def enrollment_iri(s, c, term):
    return f":e{s}-{c}-{term}"


def write_ttl(path, students, instructors, courses, prereqs, enrollments):
    out = ["@prefix : <http://example.org/uni#> .",
           "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .", ""]
    for sid, name, email, program, year in students:
        mail = f' ; :email "{email}"' if email else ""
        out.append(f':s{sid} a :Student ; :name "{name}"{mail} ; :program "{program}" ; :startYear {year} .')
    out.append("")
    for iid, name, dept in instructors:
        out.append(f':i{iid} a :Instructor ; :name "{name}" ; :dept "{dept}" .')
    out.append("")
    req = {}
    for c, p in prereqs:
        req.setdefault(c, []).append(f":{p}")
    for cid, title, credits, dept, iid in courses:
        extra = f" ; :taughtBy :i{iid}" if iid else ""
        if cid in req:
            extra += " ; :requires " + " , ".join(req[cid])
        out.append(f':{cid} a :Course ; :title "{title}" ; :credits {credits} ; :dept "{dept}"{extra} .')
    out.append("")
    for s, c, term, grade in enrollments:
        g = f" ; :grade {grade}" if grade is not None else ""
        out.append(f'{enrollment_iri(s, c, term)} a :Enrollment ; :student :s{s} ; :course :{c} ; :term "{term}"{g} .')
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


SH = ["student_id", "name", "email", "program", "start_year"]
CH = ["course_id", "title", "credits", "dept", "instructor_id"]
EH = ["student_id", "course_id", "term", "grade"]
write_csv(HERE / "students.csv", SH, STUDENTS)
write_csv(HERE / "instructors.csv", ["instructor_id", "name", "dept"], INSTRUCTORS)
write_csv(HERE / "courses.csv", CH, COURSES)
write_csv(HERE / "prerequisites.csv", ["course_id", "prereq_id"], PREREQS)
write_csv(HERE / "enrollments.csv", EH, ENROLLMENTS)
write_ttl(HERE / "uni.ttl", STUDENTS, INSTRUCTORS, COURSES, PREREQS, ENROLLMENTS)
(HERE / "courses.json").write_text(json.dumps(
    [dict(id=c[0], title=c[1], credits=c[2], tags=t) for c, t in
     zip(COURSES[:4], [["python", "beginner"], ["algorithms"], ["sql", "sparql", "cypher"], ["python", "statistics"]])],
    indent=1) + "\n")

# --- careers.ttl: another organisation that reuses the course IRIs -------------
(HERE / "careers.ttl").write_text("""\
@prefix uni: <http://example.org/uni#> .
@prefix job: <http://example.org/jobs#> .

job:data-engineer    a job:Occupation ; job:label "Data engineer" ;
    job:medianSalary 118000 ; job:usesCourse uni:CS201 , uni:CS301 .
job:data-scientist   a job:Occupation ; job:label "Data scientist" ;
    job:medianSalary 124000 ; job:usesCourse uni:CS340 , uni:STAT200 , uni:STAT310 .
job:ontologist       a job:Occupation ; job:label "Knowledge engineer" ;
    job:medianSalary 111000 ; job:usesCourse uni:CS450 , uni:CS301 .
job:statistician     a job:Occupation ; job:label "Statistician" ;
    job:medianSalary 104000 ; job:usesCourse uni:STAT200 , uni:STAT310 , uni:MATH210 .
""")

# --- big set: 2,000 students, 60 courses, about 20,000 enrollments -------------
rnd = random.Random(42)
FIRST = "Ada Ben Chen Dana Elif Femi Gita Hugo Iris Jun Kofi Lena Mina Noor Omar Pia Quin Rosa Sven Tara".split()
LAST = "Adler Brown Costa Diaz Evans Fuchs Gupta Hahn Ito Jones Khan Lopez Mori Nagy Okoye Patel Ruiz Singh Tan Vogel".split()
PROGRAMS = ["Data Science", "Computer Science", "Statistics", "Mathematics", "Economics"]
DEPTS = ["CS", "STAT", "MATH", "ECON", "BIO", "PHYS"]
TERMS = [f"{y}-{m}" for y in range(2020, 2025) for m in ("01", "08")]
GRADES = [0.0, 1.0, 1.7, 2.0, 2.3, 2.7, 3.0, 3.3, 3.7, 4.0]
WEIGHTS = [3, 3, 4, 7, 9, 12, 17, 18, 15, 12]
bs = [(i, f"{rnd.choice(FIRST)} {rnd.choice(LAST)}", f"s{i}@big.example", rnd.choice(PROGRAMS), rnd.randint(2020, 2024))
      for i in range(1, 2001)]
bc = []
for d in DEPTS:
    for k in range(10):
        bc.append((f"{d}{100 + 40 * k}", f"{d} course {k + 1}", rnd.choice([2, 3, 3, 4]), d, None))
bp = []
for d in range(len(DEPTS)):
    for k in range(1, 10):
        bp.append((bc[d * 10 + k][0], bc[d * 10 + k - 1][0]))
be = []
for s in bs:
    terms = [t for t in TERMS if int(t[:4]) >= s[4]] or TERMS[-1:]
    for c in rnd.sample(bc, rnd.randint(5, 15)):
        be.append((s[0], c[0], rnd.choice(terms), rnd.choices(GRADES, WEIGHTS)[0]))
write_csv(BIG / "students.csv", SH, bs)
write_csv(BIG / "courses.csv", CH[:4], [c[:4] for c in bc])
write_csv(BIG / "prerequisites.csv", ["course_id", "prereq_id"], bp)
write_csv(BIG / "enrollments.csv", EH, be)
write_ttl(BIG / "big.ttl", bs, [], bc, bp, be)
print(f"small: {len(ENROLLMENTS)} enrollments, big: {len(be)} enrollments")
