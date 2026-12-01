import json
import datatier
import api_utils 
import operations
import requests

from configparser import ConfigParser

def lambda_handler(event, context):
    try:
        configur = ConfigParser()
        configur.read('pp-config.ini')

        # grab env variables
        rds_endpoint = configur.get('rds', 'endpoint')
        rds_portnum = int(configur.get('rds', 'port_number'))
        rds_username = configur.get('rds', 'user_name')
        rds_pwd = configur.get('rds', 'user_pwd')
        rds_dbname = configur.get('rds', 'db_name')
        token = configur.get('github', 'token')

        dbConn = datatier.get_dbConn(rds_endpoint, rds_portnum, rds_username, rds_pwd, rds_dbname)


        # we are using one lambda function to hit, but based on what is passed into the event
        # or a.k.a what the API route, we call a specific set of logic which performs an adequate function

        # the event param has the http method (GET, POST, etc) and the path (the API route), as well as the path param we pass in

        resource = event.get("resource")
        http_method = event.get("httpMethod")
        params = {} # make sure it's not none for getting the username in the future
        if "pathParameters" in event:
            params = event.get("pathParameters") # since we don't know if we're dealing with one or two, will wait to pull out usernames in branches

        # GET /profile/{user}
        if http_method == "GET" and resource == "/profile/{user}":
            username = params.get("user") # get username from path parameter
            if username is None:
                raise Exception("username not found")

            profile = operations.get_profile(dbConn, username, token)
            return api_utils.success(200, profile)
        
        # POST /profile/{user}
        if http_method == "POST" and resource == "/profile/{user}":
            username = params.get("user") # get username from path parameter
            if username is None:
                raise Exception("username not found")

            profile = operations.post_profile(dbConn, username, token)
            return api_utils.success(200, profile)


        # GET /compare/{user1}/{user2}
        if http_method == "GET" and resource == "/compare/{user1}/{user2}":
            username1 = params.get("user1") # get username from path parameter
            username2 = params.get("user2")
            if username1 is None or username2 is None:
                raise Exception("username not found")

            comparison = operations.get_comparison(dbConn, username1, username2, token)
            return api_utils.success(200, comparison)


        return api_utils.error(400, f"questionable route: {http_method} {resource}")


    except Exception as err:
        print("**ERROR**")
        print(str(err))

        if str(err).endswith("not found"): # want to differentiate for bad username being passed
            return api_utils.error(400, str(err))

        if str(err).startswith("cooldown"):
            return api_utils.error(429, str(err)) # 429 -> too many requests 

        return api_utils.error(500, str(err))
    

    finally:
        try:
            dbConn.close()
        except:
            pass