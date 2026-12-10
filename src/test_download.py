
from nba_api.stats.endpoints import leaguegamefinder

headers = {
    "Host": "stats.nba.com",
    "Connection": "keep-alive",
    "Accept": "application/json, text/plain, */*",
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36",
    "Referer": "https://www.nba.com/",
    "Origin": "https://www.nba.com",
}

print("Connecting to NBA Stats...")

finder = leaguegamefinder.LeagueGameFinder(
    season_nullable="2023-24",
    season_type_nullable="Regular Season",
    league_id_nullable="00",
    headers=headers,
    timeout=120,
)
games = finder.get_data_frames()[0]

print("Download successful!")
print("Table size:", games.shape)
print(games.head())

home = games[games["MATCHUP"].str.contains("vs.", regex=False)]

print("Home games:", len(home))
print("Home win percentage:", round((home["WL"] == "W").mean() * 100, 2), "%")