import requests
import boto3
from datetime import datetime
from boto3.dynamodb.conditions import Key

def lambda_handler(event, context):
    # API endpoint for BTC and ETH prices in USD
    url = "https://api.coingecko.com/api/v3/simple/price?ids=bitcoin,ethereum&vs_currencies=usd"

    try:
        # Fetch price data from CoinGecko
        response = requests.get(url)
        data = response.json()

        # Extract prices as strings for consistent storage
        btc_price = str(data['bitcoin']['usd'])
        eth_price = str(data['ethereum']['usd'])

        # Current UTC timestamp in ISO format (sort key)
        timestamp = datetime.utcnow().isoformat()

        # DynamoDB resource and table
        dynamodb = boto3.resource('dynamodb')
        table = dynamodb.Table('CryptoPriceTracker')

        # Helper function to get last price for a crypto_name
        def get_last_price(crypto_name):
            # Query to get latest item by sorting timestamp descending
            response = table.query(
                KeyConditionExpression=Key('crypto_name').eq(crypto_name),
                ScanIndexForward=False,  # Descending order
                Limit=1
            )
            items = response.get('Items')
            if items:
                return items[0].get('price_usd')
            else:
                return None

        # Check last saved prices
        last_btc_price = get_last_price('bitcoin')
        last_eth_price = get_last_price('ethereum')

        # Prepare a list to track what we inserted
        inserted = []

        # Insert BTC price if changed or first time
        if btc_price != last_btc_price:
            table.put_item(Item={
                'crypto_name': 'bitcoin',
                'timestamp': timestamp,
                'price_usd': btc_price
            })
            inserted.append(f"BTC={btc_price}")

        # Insert ETH price if changed or first time
        if eth_price != last_eth_price:
            table.put_item(Item={
                'crypto_name': 'ethereum',
                'timestamp': timestamp,
                'price_usd': eth_price
            })
            inserted.append(f"ETH={eth_price}")

        if inserted:
            message = f"Inserted new prices at {timestamp}: " + ", ".join(inserted)
        else:
            message = f"No price change detected at {timestamp}, no insertion done."

        return {
            'statusCode': 200,
            'body': message
        }

    except Exception as e:
        # Catch and report errors (API issues, DynamoDB permission issues, etc.)
        return {
            'statusCode': 500,
            'body': f"Error: {str(e)}"
        }
