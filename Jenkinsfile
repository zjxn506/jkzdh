# -*- coding: utf-8 -*-
"""接口自动化测试流水线：检出 -> 装依赖 -> 跑测试 -> 生成 Allure -> 归档。"""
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
                allure includeProperties: false, jdk: '', results: [[path: 'allure-results']]
            }
        }
        stage('归档产物') {
            steps {
                archiveArtifacts artifacts: 'allure-results/**, report.xml', allowEmptyArchive: true
            }
        }
    }

    post {
        always {
            junit 'report.xml'
            cleanWs()
        }
        success {
            echo '测试全部通过，构建成功'
        }
        failure {
            echo '存在失败用例，请查看 Allure 报告定位问题'
        }
    }
}
