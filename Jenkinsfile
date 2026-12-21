pipeline {
    agent any

    stages {
        stage('检出代码') {
            steps {
                checkout scm
            }
        }

        stage('安装依赖') {
            steps {
                bat 'pip install -r requirements.txt'
            }
        }

        stage('运行测试') {
            steps {
                bat 'pytest -v --alluredir=allure-results --junitxml=report.xml'
            }
        }

        stage('生成报告') {
            steps {
                allure commandline: 'allure',
                       includeProperties: false,
                       jdk: '',
                       results: [[path: 'allure-results']]
            }
        }

        stage('归档产物') {
            steps {
                archiveArtifacts artifacts: 'report.xml', allowEmptyArchive: true
            }
        }
    }

    post {
        always {
            echo '流水线执行结束'
            deleteDir()
        }
    }
}
