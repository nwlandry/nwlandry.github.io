python build_education.py --output="../tex/education.tex"
python build_positions.py --output="../tex/positions.tex"
python build_funding.py --output="../tex/funding.tex"
python build_publications.py --output="../tex/publications.tex"
python build_presentations.py --output="../tex/presentations.tex"
python build_mentees.py --output="../tex/mentees.tex"
python build_mentee_accomplishments.py --output="../tex/mentee_accomplishments.tex"
python build_teaching.py --output="../tex/teaching.tex"
python build_service.py --output="../tex/service.tex"

cd ../tex
pdflatex -output-directory=../../assets/docs cv.tex
cd ../src