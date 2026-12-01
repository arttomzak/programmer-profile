GitHub Programmer Profile 
Arthur Zakrzewski and Cameron Lam

Both the API and frontend are deployed at these links:
    API: https://egmb7rbp5e.execute-api.us-east-2.amazonaws.com/prod
    Frontend: 

If you wanted to setup the server and client follow the below steps for each piece of the architecture

DATABASE
    1. Create a MySQL RDS instance and run the contents of schema.sql in it 

CONFIG 
    1. Create a fine-grained access token within GitHub with public repository reading privleges
    2. Find a google gemini API key to allow for our service to prompt Gemini on your behalf
    3. Fill create a file within the /lambda folder called pp-config.ini, filling in the following fields 
    to match your RDS credentials, Gemini API key, and GitHub token in this template 

    [rds]
    endpoint = 
    port_number = 
    region_name =
    user_name = 
    user_pwd = 
    db_name = 

    [github]
    token = 

    [gemini]
    api_key = 
    model = 

LAMBDA
    1. Create a Python 3.15 lambda function, and upload the contents of lambda/ including the new pp-config.ini file 
    2. Attach the pymysql and requests layers used previously in the class 

API GATEWAY
    1. Create a REST API with lambda proxy integration and CORS enabled
    2. Create the following routes 
        GET /profile/{user}
        POST /profile/{user}
        GET /compare/{user1}{user2}
    3. Deploy the gatweway

FRONTEND 
    1. Set apiBaseUrl in frontend/config.js ot the API invoke URL 
    2. Deploy through a service of your choosing 
        also can run the frontend locally with the following command in the root
            python3 -m http.server 8000 --directory frontend 