import pandas as pd
import time

print("Processing source data. This may take a few minutes.\n")
start_time = time.time()

# ==========================================

# ==========================================
print("1. Reading film titles from title.basics.tsv...")


movies_df = pd.read_csv('title.basics.tsv', sep='\t', na_values='\\N',
                        dtype={'startYear': str, 'tconst': str, 'titleType': str})


movies_df['startYear'] = pd.to_numeric(movies_df['startYear'], errors='coerce')


filtered_movies = movies_df[(movies_df['titleType'] == 'movie') & (movies_df['startYear'] >= 2020)]


movies_to_save = filtered_movies[['tconst', 'primaryTitle', 'startYear', 'genres']]
movies_to_save.to_csv('movies_nodes.csv', index=False, encoding='utf-8')


valid_movie_ids = set(filtered_movies['tconst'])
print(f"   -> Wrote {len(valid_movie_ids)} films to movies_nodes.csv\n")


del movies_df
del filtered_movies


# ==========================================

# ==========================================
print("2. Reading principal credits from title.principals.tsv...")


chunk_size = 1000000
edges_list = []

for chunk in pd.read_csv('title.principals.tsv', sep='\t', na_values='\\N', chunksize=chunk_size):

    filtered_chunk = chunk[chunk['tconst'].isin(valid_movie_ids)]
    edges_list.append(filtered_chunk)


filtered_edges = pd.concat(edges_list)


edges_to_save = filtered_edges[['tconst', 'nconst', 'category']]
edges_to_save.to_csv('movie_person_edges.csv', index=False, encoding='utf-8')


valid_person_ids = set(filtered_edges['nconst'])
print(f"   -> Wrote {len(filtered_edges)} credits for {len(valid_person_ids)} people to movie_person_edges.csv\n")


del edges_list
del filtered_edges


# ==========================================

# ==========================================
print("3. Reading people from name.basics.tsv...")

persons_list = []
for chunk in pd.read_csv('name.basics.tsv', sep='\t', na_values='\\N', chunksize=chunk_size):

    filtered_chunk = chunk[chunk['nconst'].isin(valid_person_ids)]
    persons_list.append(filtered_chunk)

filtered_persons = pd.concat(persons_list)


persons_to_save = filtered_persons[['nconst', 'primaryName', 'birthYear']]
persons_to_save.to_csv('persons_nodes.csv', index=False, encoding='utf-8')

print("   -> Wrote person details to persons_nodes.csv\n")

print(f"Completed preprocessing in {round(time.time() - start_time, 2)} seconds.")
