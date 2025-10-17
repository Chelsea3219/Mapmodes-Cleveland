'''-----------------------------------------------------------------------------------------------------------------------
II. COMMUTE MODE SHARE
format : CSV
Join to geography by GEOID
Columns :
    GEO_ID, Total_commuters, %Carpool, %Rideshare, %PublicTransportation,
    %Walking, %Biking, %Motorcycle, %OtherMeans
'''
# Prepare the Environment
import pandas as pd
from tabulate import tabulate
pd.set_option('display.max_columns', None)

#Means of Transportation Dataset
acs_path = '/Users/chelseazebaze/Desktop/datasets/ACSDT1Y2024.B08301_2025-09-29T131056 (Cuyahoga - Census Tracts)/ACSDT1Y2024.B08301-Data.csv'
df0 = pd.read_csv(acs_path)

# Cleanup
deleted_columns = [i for i in df0.columns if i.endswith('M')]
deleted_columns.append('NAME')
df0.drop(columns=deleted_columns, inplace=True) #Removes unnecessary information
df0.drop(0, axis=0, inplace=True)
df1 = df0.apply(pd.to_numeric, errors='coerce')
df1['GEO_ID'] = df0['GEO_ID']


# Create a new dataset
dictionary = {'GEO_ID' : df1['GEO_ID'],
              'Total_commuters': df1['B08301_001E'],
              '%Carpool' : 100*(df1['B08301_002E'] / df1['B08301_001E']),
              '%Rideshare' : 100*(df1['B08301_016E'] / df1['B08301_001E']),
              '%PublicTransportation' : 100*(df1['B08301_010E'] / df1['B08301_001E']),
              '%Walking' : 100*(df1['B08301_019E'] / df1['B08301_001E']),
              '%Biking': 100*(df1['B08301_018E'] / df1['B08301_001E']),
              '%Motorcycle': 100*(df1['B08301_017E'] / df1['B08301_001E']),
              '%Other_Means': 100*(df1['B08301_020E'] / df1['B08301_001E'])}
transportation = pd.DataFrame(dictionary)


# Preview the results
preview2 = tabulate(transportation, headers='keys', tablefmt='psql')
print(preview2)
