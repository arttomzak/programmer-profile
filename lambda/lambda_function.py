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

        rds_endpoint = configur.get('rds', 'endpoint')
        rds_portnum = int(configur.get('rds', 'port_number'))
        rds_username = configur.get('rds', 'user_name')
        rds_pwd = configur.get('rds', 'user_pwd')
        rds_dbname = configur.get('rds', 'db_name')

        username = "arttomzak"
        token = configur.get('github', 'token')

        dbConn = datatier.get_dbConn(rds_endpoint, rds_portnum, rds_username, rds_pwd, rds_dbname)

        # row = datatier.retrieve_one_row(dbConn, "SELECT COUNT(*) FROM profiles;")
        # print("number of profiles:", row[0])
        # return api_utils.success(200, row[0])

        data = operations.query_repos(username, token)
        res = operations.calculate_langs_loc(data)

        return api_utils.success(200, res)


    except Exception as err:
        print("**ERROR**")
        print(str(err))

        return api_utils.error(500, str(err))
    

    finally:
        try:
            dbConn.close()
        except:
            pass