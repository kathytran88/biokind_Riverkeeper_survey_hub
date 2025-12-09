import os
import pandas as pd


def is_binary_numeric_series(series: pd.Series) -> bool:
	"""
	Return True if the series (ignoring NaNs) contains only numeric values in {0, 1}.
	We coerce to numeric and drop non-finite after coercion; if coercion fails for
	all non-null rows (i.e., produces NaNs where there were values), this is False.
	"""
	# Work on a copy to avoid SettingWithCopy warnings
	values = series.dropna()
	if values.empty:
		return False
	coerced = pd.to_numeric(values, errors="coerce")
	coerced = coerced.dropna()
	if coerced.empty:
		return False
	unique_vals = set(coerced.unique().tolist())
	return unique_vals.issubset({0, 1, 0.0, 1.0})


def split_boolean_columns(input_csv_path: str,
							 booleans_out_path: str,
							 nonbooleans_out_path: str,
							 id_like_columns: list[str] | None = None) -> None:
	"""
	Split columns into boolean (strictly 0/1 numeric) vs non-boolean and write two CSVs.

	- id_like_columns: optional list of columns (e.g., respondent IDs) to preserve in the
		boolean output for reference if they exist in the input.
	"""
	df = pd.read_csv(input_csv_path)

	# Detect boolean columns
	boolean_cols: list[str] = []
	for col in df.columns:
		if is_binary_numeric_series(df[col]):
			boolean_cols.append(col)

	# Non-boolean are the rest
	nonboolean_cols = [c for c in df.columns if c not in boolean_cols]

	# Optionally prepend ID-like columns to boolean output if present
	id_cols_present: list[str] = []
	if id_like_columns:
		id_cols_present = [c for c in id_like_columns if c in df.columns]

	boolean_export_cols = id_cols_present + [c for c in boolean_cols if c not in id_cols_present]

	# Write outputs (preserving column order as in the DataFrame)
	if boolean_export_cols:
		df[boolean_export_cols].to_csv(booleans_out_path, index=False)
	else:
		# Still write an empty file with header row if no boolean columns found
		pd.DataFrame(columns=id_cols_present).to_csv(booleans_out_path, index=False)

	if nonboolean_cols:
		df[nonboolean_cols].to_csv(nonbooleans_out_path, index=False)
	else:
		pd.DataFrame().to_csv(nonbooleans_out_path, index=False)


if __name__ == "__main__":
	base_dir = os.path.dirname(__file__)
	input_csv = os.path.join(base_dir, "2019_full_survey.csv")
	booleans_csv = os.path.join(base_dir, "2019_full_survey_booleans.csv")
	nonbooleans_csv = os.path.join(base_dir, "2019_full_survey_nonbooleans.csv")

	# Common ID-like columns to preserve if present
	ids = [
		"Constituent ID",
		"Transcription Order",
	]

	split_boolean_columns(input_csv, booleans_csv, nonbooleans_csv, id_like_columns=ids)



