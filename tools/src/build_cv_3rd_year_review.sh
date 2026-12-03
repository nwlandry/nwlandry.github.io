python build_education.py --output="../tex/education_3rd_year_review.tex"
python build_positions.py --output="../tex/positions_3rd_year_review.tex"
python build_funding.py --divide-date="2024-08-10" --divide-text="\preuva" --output="../tex/funding_3rd_year_review.tex"
python build_publications.py --divide-date="2024-08-10" --divide-text="\preuva" --include-contribution --output="../tex/publications_3rd_year_review.tex"
python build_presentations.py --divide-date="2024-08-10" --divide-text="\preuva" --output="../tex/presentations_3rd_year_review.tex"
python build_mentees.py --divide-date="2024-08-10" --divide-text="\preuva" --output="../tex/mentees_3rd_year_review.tex"
python build_mentee_accomplishments.py --divide-date="2024-08-10" --divide-text="\preuva" --output="../tex/mentee_accomplishments_3rd_year_review.tex"
python build_teaching.py --divide-date="2024-08-10" --divide-text="\preuva" --output="../tex/teaching_3rd_year_review.tex"
python build_service.py --divide-date="2024-08-10" --divide-text="\preuva" --output="../tex/service_3rd_year_review.tex"

cd ../tex
pdflatex cv_3rd_year_review.tex
latexpand cv_3rd_year_review.tex > cv_3rd_year_review_combined.tex
cd ../src