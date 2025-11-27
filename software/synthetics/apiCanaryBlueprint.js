var synthetics = require('Synthetics');
const log = require('SyntheticsLogger');

const apiCanaryBlueprint = async function () {

  // Handle validation for positive scenario
  const validateSuccessfull = async function(res) {
      return new Promise((resolve, reject) => {
          if (res.statusCode < 200 || res.statusCode > 299) {
              throw res.statusCode + ' ' + res.statusMessage;
          }

          let responseBody = '';
          res.on('data', (d) => {
              responseBody += d;
          });

          res.on('end', () => {
              // Add validation on 'responseBody' here if required.
              resolve();
          });
      });
  };


  // Set request option for Verify save item
  let requestOptionsStep1 = {
      hostname: process.env.SERVICE_HOSTNAME,
      method: 'PUT',
      path: '/item/key1',
      port: '443',
      protocol: 'https:',
      body: "Secret message",
      headers: {
        "Content-Type": "text/plain"
      }
  };
  requestOptionsStep1['headers']['User-Agent'] = [synthetics.getCanaryUserAgentString(), requestOptionsStep1['headers']['User-Agent']].join(' ');

  // Set step config option for Verify save item
 let stepConfig1 = {
      includeRequestHeaders: true,
      includeResponseHeaders: true,
      includeRequestBody: true,
      includeResponseBody: true,
      restrictedHeaders: [],
      continueOnHttpStepFailure: true
  };

  await synthetics.executeHttpStep('Verify save item', requestOptionsStep1, validateSuccessfull, stepConfig1);

  // Set request option for Verify retrieve item
  let requestOptionsStep2 = {
      hostname: process.env.SERVICE_HOSTNAME,
      method: 'GET',
      path: '/item/key1',
      port: '443',
      protocol: 'https:',
      body: "",
      headers: {}
  };
  requestOptionsStep2['headers']['User-Agent'] = [synthetics.getCanaryUserAgentString(), requestOptionsStep2['headers']['User-Agent']].join(' ');

  // Set step config option for Verify retrieve item
 let stepConfig2 = {
      includeRequestHeaders: true,
      includeResponseHeaders: true,
      includeRequestBody: true,
      includeResponseBody: true,
      restrictedHeaders: [],
      continueOnHttpStepFailure: true
  };

  await synthetics.executeHttpStep('Verify retrieve item', requestOptionsStep2, validateSuccessfull, stepConfig2);


};

exports.handler = async () => {
  return await apiCanaryBlueprint();
};


