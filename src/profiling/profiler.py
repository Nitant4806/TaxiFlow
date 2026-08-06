



def profile_db(df):
    len(df.columns)
    print(df.columns)
    print(df.memory_usage(deep=True))
    print(df.isnull().sum())
    print(df.duplicated().sum())
    print(df.describe(include="all"))
    df.info()


       