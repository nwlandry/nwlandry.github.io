python build_education.py --output="../tex/education.tex"
python build_positions.py --output="../tex/positions.tex"
python build_funding.py --divide-date="2024-08-10" --divide-text="\preuva" --output="../tex/funding.tex"
python build_pubs.py --divide-date="2024-08-10" --divide-text="\preuva" --include-contribution --output="../tex/publications.tex"
python build_presentations.py --divide-date="2024-08-10" --divide-text="\preuva" --output="../tex/presentations.tex"
python build_mentees.py --divide-date="2024-08-10" --divide-text="\preuva" --output="../tex/mentees.tex"
python build_mentee_accomplishments.py --divide-date="2024-08-10" --divide-text="\preuva" --output="../tex/mentee_accomplishments.tex"
python build_teaching.py --divide-date="2024-08-10" --divide-text="\preuva" --output="../tex/teaching.tex"
python build_service.py --divide-date="2024-08-10" --divide-text="\preuva" --output="../tex/service.tex"

cd ../tex
pdflatex cv_3rd_year_review.tex
cd ../src