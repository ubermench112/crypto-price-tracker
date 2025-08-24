
# Crypto Price Tracker (AWS Lambda + EventBridge + DynamoDB+Python)
This is a small project I built to track Bitcoin and Ethereum prices using AWS Lambda and DynamoDB. The idea was to make a serverless pipeline that only stores prices when they change, to save on free-tier costs.I learned a lot while figuring out how to query DynamoDB efficiently and handle API quirks.

[Architecture](serverless-architecture-crypto-prices.png)

---

## What it does

1.I set up EventBridge to trigger Lambda on a schedule (currently every 15 minutes).

2.Lambda fetches latest prices from CoinGecko (/simple/price endpoint).

3.Before inserting, it checks if the price changed since the last save. If not, it skips writing to DynamoDB.

4.Stores data in DynamoDB with ISO8601 timestamps.

5.Logs everything to CloudWatch (helps to see if it worked or failed—trust me, I needed this a few times 😅).---

# Tech Stack

1.AWS Lambda (Python 3.x)

2.Amazon EventBridge

3.Amazon DynamoDB

4.CloudWatch Logs

5.CoinGecko Public API

---

# DynamoDB Table Design

Table: CryptoPriceTracker
  
Attribute	Type	Key	         Notes
crypto_name	String	Partition	 bitcoin / ethereum
timestamp	String	Sort	         ISO8601 UTC string, e.g., 2025-08-24T18:22:35Z
price_usd	String	—	         Stored as string to avoid float issues

Using timestamp as sort key makes it easy to query the latest price per crypto.
---

#How it works (Flow)

1.EventBridge triggers Lambda on schedule.

2.Lambda calls CoinGecko API for BTC and ETH prices.

3.Lambda queries DynamoDB for last saved price of each coin.

4.Inserts new price only if it changed since last save.

5.Logs outcome in CloudWatch (so you can check what actually happened).
---

# Lambda Code (core)

import requests
import boto3
from datetime import datetime
from boto3.dynamodb.conditions import Key

def lambda_handler(event, context):
    url = "https://api.coingecko.com/api/v3/simple/price?ids=bitcoin,ethereum&vs_currencies=usd"

    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()

        btc_price = str(data['bitcoin']['usd'])
        eth_price = str(data['ethereum']['usd'])

        timestamp = datetime.utcnow().isoformat()

        dynamodb = boto3.resource('dynamodb')
        table = dynamodb.Table('CryptoPriceTracker')

        def get_last_price(crypto_name):
            resp = table.query(
                KeyConditionExpression=Key('crypto_name').eq(crypto_name),
                ScanIndexForward=False,
                Limit=1
            )
            items = resp.get('Items')
            return items[0].get('price_usd') if items else None

        last_btc = get_last_price('bitcoin')
        last_eth = get_last_price('ethereum')

        inserted = []

        if btc_price != last_btc:
            table.put_item(Item={
                'crypto_name': 'bitcoin',
                'timestamp': timestamp,
                'price_usd': btc_price
            })
            inserted.append(f"BTC={btc_price}")

        if eth_price != last_eth:
            table.put_item(Item={
                'crypto_name': 'ethereum',
                'timestamp': timestamp,
                'price_usd': eth_price
            })
            inserted.append(f"ETH={eth_price}")

        if inserted:
            return { 'statusCode': 200, 'body': f"Inserted new prices at {timestamp}: " + ", ".join(inserted) }
        else:
            return { 'statusCode': 200, 'body': f"No price change detected at {timestamp}, no insertion done." }

    except Exception as e:
        return { 'statusCode': 500, 'body': f"Error: {str(e)}" }


# Deployment (Console – quick start)

1. Create DynamoDB table

Name: CryptoPriceTracker

Partition key: crypto_name (String)

Sort key: timestamp (String)

Billing mode: On-demand

2.Create IAM role for Lambda

Trust policy: lambda.amazonaws.com

Minimum permissions for DynamoDB and CloudWatch

3.Create Lambda function

Runtime: Python 3.x

Handler: lambda_function.lambda_handler

Role: select the IAM role

4.Add EventBridge schedule

Schedule: rate(15 minutes)

Target: Lambda function

5.Test manually

Run with {} payload

Check CloudWatch logs to see the result     ```

3. **Create the Lambda function**
   - Runtime: **Python 3.x**
   - Handler: `lambda_function.lambda_handler`
   - Role: select the role from step 2
   - Upload code: zip with `lambda_function.py` and dependencies (if any)

4. **Add EventBridge schedule**
   - Rule name: `crypto-price-schedule`
   - Schedule: `rate(5 minutes)` (tweak as needed)
   - Target: your Lambda function

5. **Test**
   - Run a **Test** event with an empty `{}` payload.
   - Check **CloudWatch Logs** for messages and verify new items in DynamoDB.

---

# Local Packaging (optional)
mkdir package && cd package
pip install -t . requests
zip -r ../deployment.zip .
cd ..
zip -g deployment.zip lambda_function.py

Upload deployment.zip to Lambda.

---

##  Cost & Free‑Tier Notes

DynamoDB on-demand: only pay when inserting (inserts happen only if price changed)

Lambda + EventBridge: well within free tier for this frequency

Always check AWS billing and CloudWatch metrics when experimenting

---

##Troubleshooting
While building this project, I ran into a few real issues:

Lambda was triggering but not inserting data:
Sometimes the Lambda would run, but nothing would appear in DynamoDB. I realized this was because the IAM role didn’t have the right permissions. I had to create a role, attach the required policy, and adjust the inline permissions to allow PutItem and Query on my table.

Schedule interval too short:
Initially, I set the EventBridge schedule to 0.3 seconds, thinking it would fetch prices quickly. This caused failures because the API or Lambda didn’t have enough time to respond. I later increased it to 1 minute, which worked reliably.

#API quirks & small issues:

Sometimes CoinGecko throttled requests.

Storing prices as floats caused small rounding issues, so I switched to strings.


#Possible Extensions

Track more coins

Serve latest price through API Gateway

Build a dashboard (React, Plotly)

Export data to S3 (CSV/Parquet) for analytics---

Author

Ramanand Ramdev Singh — Crypto Price Tracker (serverless).
Learning project. Feel free to fork or suggest improvements.
