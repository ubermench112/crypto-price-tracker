import requests       # to call CoinGecko API
import boto3          # AWS SDK - talking to DynamoDB
from datetime import datetime  # to add timestamps to records

def lambda_handler(event, context):
    """
    Lambda function to grab BTC/ETH prices and save them in DynamoDB.
    Avoids inserting the same price twice in a row (basic deduplication).
    """

    # CoinGecko API endpoint (free public one)
    url = "https://api.coingecko.com/api/v3/simple/price?ids=bitcoin,ethereum&vs_currencies=usd"

    try:
        # Call the API
        response = requests.get(url)
        data = response.json()  # Expecting a dict like {'bitcoin': {'usd': 12345}, 'ethereum': {'usd': 678}}

        # Pull prices out (convert to strings just to keep DynamoDB storage consistent)
        btc_price = str(data['bitcoin']['usd'])
        eth_price = str(data['ethereum']['usd'])

        # Timestamp for when we fetched this (UTC so it’s consistent)
        timestamp = datetime.utcnow().isoformat()

        # Connect to DynamoDB (Lambda role creds should already allow this)
        dynamodb = boto3.resource('dynamodb')
        
        # *** IMPORTANT: Use your correct DynamoDB table name here ***
        table = dynamodb.Table('CryptoPriceTracker')

        # --- Deduplication check ---
        # Grab latest record and compare prices.
        # Using scan here for simplicity, but in production use Query with sort key.
        latest_items = table.scan(Limit=1)  # only pulling 1 item back

        if latest_items.get('Items'):  # if the table isn’t empty yet
            # Sort by timestamp so the newest record is first
            last_item = sorted(latest_items['Items'], key=lambda x: x['timestamp'], reverse=True)[0]

            # If the prices haven’t changed since last run, skip inserting
            if last_item['BTC_USD'] == btc_price and last_item['ETH_USD'] == eth_price:
                print("No price change, skipping DB insert.")  # shows in CloudWatch logs
                return {
                    'statusCode': 200,
                    'body': f"Duplicate prices — skipped. BTC={btc_price}, ETH={eth_price}"
                }

        # If prices changed or first run → insert new record
        table.put_item(Item={
            'timestamp': timestamp,  # partition key
            'BTC_USD': btc_price,
            'ETH_USD': eth_price
        })

        print(f"Inserted new prices: BTC={btc_price}, ETH={eth_price} at {timestamp}")

        return {
            'statusCode': 200,
            'body': f"Inserted: BTC={btc_price}, ETH={eth_price} at {timestamp}"
        }

    except Exception as e:
        print(f"Error occurred: {str(e)}")
        return {
            'statusCode': 500,
            'body': f"Error: {str(e)}"
        }
