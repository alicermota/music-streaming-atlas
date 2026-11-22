import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
print(f"pandas: {pd.__version__} | numpy: {np.__version__} | matplotlib:"
    f" {plt.matplotlib.__version__} | seaborn: {sns.__version__}")


# 1. Carregar os dados
df = pd.read_csv('artist_streams.csv')
print(df.head())
print(f"Initial dimensions of the dataset: {df.shape}")

# 2. Auditoria e Tratamento de Duplicados
print("\n Duplicated")
exact_duplicates = df.duplicated().sum()
id_duplicates = df.duplicated(subset=['Artist ID']).sum()
print(f"Equal rows: {exact_duplicates}")
print(f"Duplicated artist IDs: {id_duplicates}")

# Remover duplicados exatos (mantendo a primeira ocorrência)
df = df.drop_duplicates().reset_index(drop=True)
print(f"Dimensions after removing exact duplicates: {df.shape}")

# Verificar se existem IDs de artistas repetidos (múltiplas linhas para o mesmo ID)
id_duplicates_count = df.duplicated(subset=['Artist ID']).sum()
print(f"Number of rows with duplicate Artist IDs: {id_duplicates_count}")

#verificar outros possiveis problemas


# 3. Auditoria de Valores em Falta
print("\n Missing Values")
missing_values = df.isnull().sum()
print(missing_values[missing_values > 0])

# Checking the categories name
for col in ["Sex", "Country of Origin", "Primary Language", "Primary Genre", "Artist Type"]:
    print(f"\n{col}:")
    print(df[col].value_counts(dropna=False))

# Remover a linha completamente vazia ou sem nome de artista, se existir
# (Verificamos linhas onde 'Artist Name' ou 'Artist ID' são NaN)
df = df.dropna(subset=['Artist Name', 'Artist ID']).reset_index(drop=True)
print(f"Dimensions after removing regists without a name/ID: {df.shape}")

# Fix a spelling mistake in the genre (confirmed: the Brazilian genre is "Sertanejo")
print("Rows with 'Sertanjeo':", (df["Primary Genre"] == "Sertanjeo").sum())   
df["Primary Genre"] = df["Primary Genre"].replace("Sertanjeo", "Sertanejo")

# Sex is missing for 22 artists: are they all groups?
print(df[df["Sex"].isna()]["Artist Type"].value_counts())
# all 22 are groups


# 4. Verificação de Tipos de Dados e Formatos
print("\n Types of data and conversions")
numeric_cols = ['Debut Year', 'Total Streams', 'Lead Streams', 'Feature Streams', 'Solo Streams', 'Collaborative Streams', 'Year']

# Missing values before the conversions
nan_before = df[numeric_cols + ["Update Date"]].isna().sum().sum()

df['Update Date'] = pd.to_datetime(df['Update Date'], errors='coerce')
for col in numeric_cols:
    df[col] = pd.to_numeric(df[col], errors='coerce')

# Missing values after the conversions: if a value could not be converted it would become NaN
nan_after = df[numeric_cols + ["Update Date"]].isna().sum().sum()
print("Missing values created by the conversions:", nan_after - nan_before)
print(df.dtypes)


# 5. Validação das Relações de Streams

for a, b in [("Solo Streams", "Collaborative Streams"),("Lead Streams", "Feature Streams")]:
    ok = df[["Total Streams", a, b]].notna().all(axis=1)
    diff = ((df["Total Streams"] - df[a] - df[b]).abs() / df["Total Streams"])[ok]
    print(f"Total = {a} + {b}: {ok.sum()} rows checked, "
        f"{(diff > 0.01).sum()} differ by more than 1%, "
        f"{(diff > 0.001).sum()} differ by more than 0.1%")
        

df.to_csv('artist_streams_clean.csv', index=False)
print(df.head())
print("\nDataset ready for use.")
#falta responder a parte teorica:
#how did you handle the duplicates/missing values? Justify your decisions. 
#Are there any other data quality issues that you found?
#If so, what are they and how did you handle them?


# 6. Answers to Assigned Questions (2a and 2b)
print("\nAnswering the questions")

# 2a) Number of unique artists and total Pop artists
unique_artists = df['Artist ID'].nunique()
pop_artists = df[df['Primary Genre'].str.lower() == 'pop'].shape[0]
print(f"a) Number of unique artists: {unique_artists}")
print(f"   Number of Pop artists: {pop_artists}")

# 2b) Most common primary genre and how many artists belong to it
most_common_genre = df['Primary Genre'].mode()[0]
count_genre = (df['Primary Genre'] == most_common_genre).sum()
print(f"b) Most common primary genre: '{most_common_genre}' with {count_genre} artists.")

# 2c) Most common country of origin and how many artists are from it
most_common_country = df['Country of Origin'].mode()[0]
count_country = (df['Country of Origin'] == most_common_country).sum()
print(f"c) Most common country of origin: '{most_common_country}' with {count_country} artists.")

# 2d) Top 3 most common primary languages and plot
top_languages = df['Primary Language'].value_counts().head(3)
print(f"d) Top 3 most common primary languages:\n{top_languages}")

# Plot for top 3 languages
plt.figure(figsize=(8, 5))
sns.barplot(x=top_languages.index, y=top_languages.values)
plt.title('Top 3 Most Common Primary Languages Among Artists')
plt.xlabel('Primary Language')
plt.ylabel('Number of Artists')
plt.show()

#Aditional first insight 
print((df.groupby('Primary Genre')['Total Streams'].sum() / df['Total Streams'].sum() * 100).round(1).sort_values(ascending=False).head(5))
genre_counts = df['Primary Genre'].value_counts()        
top = genre_counts[genre_counts >= 20].index           

by_genre = (df[df['Primary Genre'].isin(top)]
            .groupby('Primary Genre')['Total Streams']
            .agg(['count', 'median', 'sum'])
            .sort_values('sum', ascending=False))
print(by_genre)

fig, ax = plt.subplots(figsize=(8, 5))
ax.bar(by_genre.index, by_genre['sum'] / 1000)
ax.set_title('Total streams by primary genre (genres with 20+ artists)')
ax.set_xlabel('Primary genre')
ax.set_ylabel('Total streams (billions)')
plt.show()

# Share of artists vs share of streams, by genre (genres with 20+ artists)
share_artists = genre_counts[top] / len(df) * 100
share_streams = (df[df['Primary Genre'].isin(top)].groupby('Primary Genre')['Total Streams'].sum()
                 / df['Total Streams'].sum() * 100)

shares = pd.DataFrame({'% of artists': share_artists, '% of streams': share_streams}).round(1)
shares = shares.sort_values('% of streams', ascending=False)
print(shares)

shares.plot(kind='bar', figsize=(9, 5),rot=45)
plt.title('Share of artists vs share of streams by genre (genres with 20+ artists)')
plt.xlabel('Primary genre')
plt.ylabel('% of total')
plt.show()

#Question: Are the genres with the most artists also the genres with the most streams?


#Answer: Yes. Hip-Hop and Pop have the most streams: Hip-Hop has about 25% of
#  all streams and Pop about 24%, so together they have almost half. They are also
# the two genres with the most artists (115 (it only appears 113 because two of them do
#  not have the total streams data) and 102). The typical (median) artist
#  has similar streams in most genres: 13.7 billion for Hip-Hop, 12.6 billion for Pop,
#  12.9 billion for Reggaeton, 13.1 billion for R&B and 14.7 billion for EDM.
#  Rock (10.6 billion) and Latin (9.9 billion) are a little lower. So a genre has
#  high total streams mainly because it has many artists, not because each artist
#  has more streams. This only describes the artists in this dataset. It does not
#  mean that a genre causes more streams.


